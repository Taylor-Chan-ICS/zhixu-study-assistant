"""Import only verified runtime resources from a downloaded classmate release.

Never extracts a database, configuration, credentials or application source.
"""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import tempfile
from zipfile import ZipFile

ROOT=Path(__file__).resolve().parents[1]
PREFIXES=('.runtime/materials/shared-attachment-',
          '.runtime/review-20261118/postgres/pgsql/', 'vendor/', 'data/course_attachments/')
MAX_BYTES=600*1024*1024


def digest(path):
    checksum=hashlib.sha256()
    with path.open('rb') as source:
        for block in iter(lambda:source.read(1024*1024),b''):checksum.update(block)
    return checksum.hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive',type=Path,required=True)
    args=parser.parse_args()
    copied=reused=total=0
    with ZipFile(args.archive) as archive:
        manifests = [
            name for name in archive.namelist()
            if len(PurePosixPath(name).parts) == 2 and PurePosixPath(name).name == '分享包文件清单.json'
        ]
        if len(manifests)!=1:raise SystemExit('Expected exactly one release file manifest')
        prefix=manifests[0].rsplit('/',1)[0]+'/'
        index=json.loads(archive.read(manifests[0]))
        for entry in index['files']:
            relative=entry['path']
            if not relative.startswith(PREFIXES):continue
            parts=PurePosixPath(relative)
            if parts.is_absolute() or '..' in parts.parts or '\\' in relative or ':' in relative:
                raise SystemExit('Unsafe release path')
            path=(ROOT/Path(*parts.parts)).resolve()
            if not path.is_relative_to(ROOT):raise SystemExit('Resource target leaves project')
            if not isinstance(entry['size'],int) or entry['size']<0:raise SystemExit('Invalid resource size')
            total+=entry['size']
            if total>MAX_BYTES:raise SystemExit('Release resources exceed the allowed size')
            member=archive.getinfo(prefix+relative)
            if member.file_size!=entry['size']:raise SystemExit('Release resource size mismatch')
            if path.exists():
                if not path.is_file() or digest(path)!=entry['sha256']:
                    raise SystemExit('Existing resource differs; preserved without overwrite: '+relative)
                reused+=1;continue
            path.parent.mkdir(parents=True,exist_ok=True)
            temporary=None
            try:
                with archive.open(member) as source, tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as target:
                    temporary=Path(target.name)
                    checksum=hashlib.sha256();size=0
                    while block:=source.read(1024*1024):
                        size+=len(block);checksum.update(block);target.write(block)
                if size!=entry['size'] or checksum.hexdigest()!=entry['sha256']:
                    raise SystemExit('Release checksum mismatch: '+relative)
                if path.exists():raise SystemExit('Resource appeared while importing; preserved: '+relative)
                temporary.rename(path);temporary=None;copied+=1
            finally:
                if temporary:temporary.unlink(missing_ok=True)
    print(json.dumps({'copied':copied,'reused':reused,'resource_bytes':total,'source_files_untouched':True},ensure_ascii=False))


if __name__=='__main__':main()
