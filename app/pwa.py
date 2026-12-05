import hashlib
import json
import re
from functools import lru_cache

from fastapi import APIRouter
from fastapi.responses import FileResponse, Response

from .config import ROOT

router = APIRouter(include_in_schema=False)
WEB = ROOT / 'web'
REVALIDATE = {'Cache-Control': 'no-cache'}


@lru_cache(maxsize=1)
def worker_source():
    index = (WEB / 'index.html').read_bytes()
    assets = set(re.findall(r'(?:href|src)="(/static/[\w./-]+)"', index.decode('utf-8')))
    manifest = (WEB / 'manifest.webmanifest').read_bytes()
    assets.update(icon['src'] for icon in json.loads(manifest)['icons'])
    assets.add('/static/pwa/room-cover.webp')
    worker = (WEB / 'sw.js').read_bytes()
    revision = hashlib.sha256(index + manifest + worker + (WEB / 'offline.html').read_bytes())
    for url in sorted(assets):
        revision.update(url.encode())
        revision.update((WEB / url.removeprefix('/static/')).read_bytes())
    return worker.decode().replace('__PWA_REVISION__', revision.hexdigest()[:20]).replace(
        '__PWA_ASSETS__', json.dumps(sorted(assets)))


@router.get('/manifest.webmanifest')
def web_manifest():
    return FileResponse(WEB / 'manifest.webmanifest', media_type='application/manifest+json', headers=REVALIDATE)


@router.get('/sw.js')
def service_worker():
    return Response(worker_source(), media_type='text/javascript', headers=REVALIDATE)


@router.get('/offline.html')
def offline_page():
    return FileResponse(WEB / 'offline.html', media_type='text/html', headers=REVALIDATE)
