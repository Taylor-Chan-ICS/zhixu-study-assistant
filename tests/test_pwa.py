import json
import re
from io import BytesIO

from fastapi.testclient import TestClient
from PIL import Image

from app import pwa
from app.main import app


def test_manifest_icons_and_worker_scope():
    with TestClient(app) as client:
        home = client.get('/')
        manifest = client.get('/manifest.webmanifest')
        worker = client.get('/sw.js')
        offline = client.get('/offline.html')
        assert 'href="/manifest.webmanifest"' in home.text
        assert manifest.headers['content-type'] == 'application/manifest+json'
        assert worker.headers['content-type'].startswith('text/javascript')
        assert worker.headers['cache-control'] == manifest.headers['cache-control'] == 'no-cache'
        assert '暂时无法连接' in offline.text

        info = manifest.json()
        assert (info['start_url'], info['scope'], info['display']) == ('/', '/', 'standalone')
        assert {(icon['sizes'], icon['purpose']) for icon in info['icons']} == {
            ('192x192', 'any'), ('512x512', 'any'), ('512x512', 'maskable'),
        }
        icons = [(icon['src'], int(icon['sizes'].split('x')[0])) for icon in info['icons']]
        icons.append(('/static/pwa/apple-touch-icon.png', 180))
        for path, size in icons:
            response = client.get(path)
            assert response.headers['content-type'] == 'image/png'
            assert Image.open(BytesIO(response.content)).size == (size, size)

        assets = set(json.loads(re.search(r'new Set\((\[[^\n]+\])\)', worker.text)[1]))
        assert {'/static/mobile.css', '/static/pwa.js', *(path for path, _ in icons)} <= assets
        assert all(path.startswith('/static/') for path in assets)
        assert re.search(r"CACHE_PREFIX \+ '[0-9a-f]{20}'", worker.text)


def test_worker_revision_changes_when_shell_asset_changes(monkeypatch, tmp_path):
    initial = pwa.worker_source()
    # Recreate only the files the generated worker reads.
    paths = json.loads(re.search(r'new Set\((\[[^\n]+\])\)', initial)[1])
    for name in ['index.html', 'manifest.webmanifest', 'offline.html', 'sw.js',
                 *(url.removeprefix('/static/') for url in paths)]:
        dest = tmp_path / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes((pwa.WEB / name).read_bytes())
    monkeypatch.setattr(pwa, 'WEB', tmp_path)
    assert pwa.worker_source.__wrapped__() == initial
    style = tmp_path / 'mobile.css'
    style.write_bytes(style.read_bytes() + b'\n/* new release */')
    assert pwa.worker_source.__wrapped__() != initial
