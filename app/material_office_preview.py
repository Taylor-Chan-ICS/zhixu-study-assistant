"""Render original Office attachments as local PDF previews."""
import hashlib
import os
import re
import shutil
import signal
import subprocess
from pathlib import Path
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile
from zlib import error as InflateError


OFFICE_EXTENSIONS = frozenset({'.doc', '.docx', '.ppt', '.pptx'})
MAX_BYTES = 50 * 1024 * 1024
MAX_EXPANDED_BYTES = 200 * 1024 * 1024
MAX_PDF_BYTES = 100 * 1024 * 1024
TIMEOUT_SECONDS = 240
CACHE = Path(__file__).resolve().parents[1] / '.runtime' / 'material_office_previews'
DOCUMENT_PARTS = {'.docx': 'word/document.xml', '.pptx': 'ppt/presentation.xml'}
OLE_HEADER = b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1'

# A fresh profile never loads the desktop user's settings or trusted locations.
PROFILE_SETTINGS = """<?xml version="1.0" encoding="UTF-8"?>
<oor:items xmlns:oor="http://openoffice.org/2001/registry">
  <item oor:path="/org.openoffice.Office.Common/Security/Scripting">
    <prop oor:name="DisableMacrosExecution" oor:op="fuse"><value>true</value></prop>
    <prop oor:name="DisableActiveContent" oor:op="fuse"><value>true</value></prop>
    <prop oor:name="DisableOLEAutomation" oor:op="fuse"><value>true</value></prop>
    <prop oor:name="BlockUntrustedRefererLinks" oor:op="fuse"><value>true</value></prop>
  </item>
  <item oor:path="/org.openoffice.Office.Writer/Content/Update">
    <prop oor:name="Link" oor:op="fuse"><value>2</value></prop>
  </item>
</oor:items>
"""


class PreviewError(Exception):
    def __init__(self, message, status_code):
        super().__init__(message)
        self.status_code = status_code


def _converter():
    configured = os.environ.get('LIBREOFFICE_PATH')
    if configured:
        executable = shutil.which(configured)
        return str(Path(executable).resolve()) if executable else None
    for command in ('soffice.com', 'soffice', 'libreoffice'):
        if executable := shutil.which(command):
            return str(Path(executable).resolve())
    if os.name == 'nt':
        if local_app_data := os.environ.get('LOCALAPPDATA'):
            bundled = Path(local_app_data) / 'ZhixuOfficeRenderer' / 'program' / 'soffice.com'
            if bundled.is_file():
                return str(bundled)
        for folder in ('ProgramFiles', 'ProgramFiles(x86)', 'LOCALAPPDATA'):
            if root := os.environ.get(folder):
                for filename in ('soffice.com', 'soffice.exe'):
                    candidate = Path(root) / 'LibreOffice' / 'program' / filename
                    if candidate.is_file():
                        return str(candidate)
    return None


def _checked_copy(path, destination, checksum):
    digest = hashlib.sha256()
    size = 0
    with path.open('rb') as source, destination.open('xb') as output:
        while block := source.read(1024 * 1024):
            size += len(block)
            if size > MAX_BYTES:
                raise PreviewError(f'文件超过 {MAX_BYTES // 1024 // 1024} MB，请下载原文件。', 413)
            digest.update(block)
            output.write(block)
    if digest.hexdigest() != checksum:
        raise PreviewError('原文件校验失败，请重新上传。', 422)


def _check_document(path, suffix):
    if suffix not in DOCUMENT_PARTS:
        with path.open('rb') as source:
            if source.read(len(OLE_HEADER)) != OLE_HEADER:
                raise PreviewError('文件内容与扩展名不符，请另存为新版 Office 格式。', 422)
        return
    try:
        with ZipFile(path) as archive:
            entries = archive.infolist()
            if len(entries) > 10000 or sum(item.file_size for item in entries) > MAX_EXPANDED_BYTES:
                raise PreviewError('Office 文件解压后过大，请下载原文件。', 413)
            archive.getinfo(DOCUMENT_PARTS[suffix])
            archive.getinfo('[Content_Types].xml')
            for item in entries:
                if not item.filename.endswith('.rels'):
                    continue
                if item.file_size > 1024 * 1024:
                    raise PreviewError('Office 文件包含过大的关系索引，请下载原文件。', 413)
                for relation in ElementTree.fromstring(archive.read(item)):
                    external = relation.get('TargetMode', '').lower() == 'external'
                    if external and not relation.get('Type', '').endswith('/hyperlink'):
                        raise PreviewError('文件含外部资源，请嵌入这些资源后重新上传。', 422)
    except (BadZipFile, EOFError, InflateError, KeyError, RuntimeError, ElementTree.ParseError) as exc:
        raise PreviewError('Office 文件无法读取，请重新保存后上传。', 422) from exc


def is_pdf(path):
    try:
        size = path.stat().st_size
        if 10 <= size <= MAX_PDF_BYTES:
            with path.open('rb') as stream:
                if stream.read(5) != b'%PDF-':
                    return False
                stream.seek(max(0, size - 1024))
                return stream.read().rstrip().endswith(b'%%EOF')
    except OSError:
        pass
    return False


def _stop_conversion(process):
    if os.name == 'nt':
        taskkill = Path(os.environ.get('SystemRoot', r'C:\Windows')) / 'System32' / 'taskkill.exe'
        try:
            subprocess.run([str(taskkill), '/T', '/F', '/PID', str(process.pid)],
                           timeout=5, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           creationflags=subprocess.CREATE_NO_WINDOW)
        except (OSError, subprocess.TimeoutExpired):
            pass
        if process.poll() is None:
            process.kill()
    else:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    process.wait()


def _convert(executable, workdir, source):
    profile = workdir / 'profile'
    (profile / 'user').mkdir(parents=True)
    (profile / 'user' / 'registrymodifications.xcu').write_text(PROFILE_SETTINGS, encoding='utf-8')
    export_filter = 'writer_pdf_Export' if source.suffix.startswith('.doc') else 'impress_pdf_Export'
    command = [executable, '-env:UserInstallation=' + profile.as_uri(),
               '--headless', '--nologo', '--nodefault', '--nofirststartwizard', '--norestore',
               '--convert-to', 'pdf:' + export_filter, '--outdir', str(workdir), str(source)]
    # LibreOffice only needs platform settings from the server environment.
    allowed = {'PATH', 'SYSTEMROOT', 'WINDIR', 'TMP', 'TEMP', 'TMPDIR', 'HOME', 'USERPROFILE',
               'APPDATA', 'LOCALAPPDATA', 'PROGRAMFILES', 'PROGRAMFILES(X86)', 'PROGRAMDATA',
               'LANG', 'LC_ALL', 'LC_CTYPE', 'FONTCONFIG_FILE', 'FONTCONFIG_PATH', 'SAL_USE_VCLPLUGIN'}
    environment = {name: value for name, value in os.environ.items() if name.upper() in allowed}
    settings = {'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {'start_new_session': True}
    environment.update(HOME=str(workdir), TMPDIR=str(workdir), TMP=str(workdir), TEMP=str(workdir))
    with subprocess.Popen(command, cwd=workdir, env=environment, stdin=subprocess.DEVNULL,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **settings) as process:
        try:
            if process.wait(timeout=TIMEOUT_SECONDS) != 0:
                raise PreviewError('无法生成预览，请下载原文件。', 422)
        except subprocess.TimeoutExpired as exc:
            _stop_conversion(process)
            raise PreviewError('生成预览超时，请下载原文件。', 504) from exc
        except BaseException:
            _stop_conversion(process)
            raise


def cache_target(filename, checksum):
    suffix = Path(filename).suffix.lower()
    if suffix not in OFFICE_EXTENSIONS:
        raise PreviewError('该文件类型不支持 Office 预览。', 415)
    if not isinstance(checksum, str) or not re.fullmatch(r'[a-f0-9]{64}', checksum):
        raise PreviewError('原文件校验值无效。', 422)
    return CACHE.resolve() / f'v2-{checksum}-{suffix[1:]}.pdf'


def render(path, filename, checksum, directory):
    """Build one verified PDF in a worker-owned, disposable directory."""
    suffix = Path(filename).suffix.lower()
    cache_target(filename, checksum)
    if path.stat().st_size > MAX_BYTES:
        raise PreviewError(f'课件超过 {MAX_BYTES // 1024 // 1024} MiB 在线预览上限，请下载原文件。', 413)
    source = directory / ('document' + suffix)
    _checked_copy(path, source, checksum)
    _check_document(source, suffix)
    executable = _converter()
    if not executable:
        raise PreviewError('转换服务缺少 LibreOffice，请联系管理员。', 503)
    _convert(executable, directory, source)
    pdf = source.with_suffix('.pdf')
    if not is_pdf(pdf):
        raise PreviewError('转换器未生成有效 PDF，请下载原文件。', 422)
    return pdf
