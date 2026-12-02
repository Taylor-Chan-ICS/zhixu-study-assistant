"""Serve original text files and file preview errors in a browser tab."""
from html import escape

from fastapi.responses import HTMLResponse, PlainTextResponse

from . import materials

TEXT_EXTENSIONS = {'.txt', '.md'}
PREVIEW_HEADERS = {
    'Content-Security-Policy': "default-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
    'Cache-Control': 'private, no-store',
}


def office_reader(filename, mid, download_url, *, slides):
    title = escape(filename)
    url = f'/api/v1/materials/{mid}/preview'
    return HTMLResponse(f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title} · 课件预览</title><link rel="stylesheet" href="/static/office-reader.css"></head>
<body data-status="{url}/status" data-pdf="{url}?file=true" data-slides="{int(slides)}">
<header><h1>{title}</h1><nav aria-label="预览操作">
<span id="controls" hidden><button id="prev" aria-label="上一页">上一页</button>
<output id="counter"></output><button id="next" aria-label="下一页">下一页</button>
<button id="smaller" aria-label="缩小">−</button><output id="zoom">100%</output><button id="larger" aria-label="放大">＋</button>
</span><button id="full" hidden>全屏</button><button id="custom" hidden>逐页阅读</button><a href="{escape(download_url)}" download>下载原文件</a></nav></header>
<p role="status">正在读取课件预览状态…</p><button id="retry" hidden>重试</button>
<a id="native" href="{url}?file=true" hidden>使用浏览器打开 PDF</a>
<iframe id="embedded" title="PDF 阅读器" hidden></iframe><main id="pages" aria-label="课件页面" tabindex="0"></main>
<script type="module" src="/static/office-reader.mjs"></script></body></html>""",
        headers={'Cache-Control': 'private, no-store',
                 'Content-Security-Policy': "default-src 'self'; script-src 'self'; worker-src 'self'; "
                 "img-src 'self' blob: data:; font-src 'self' blob: data:; style-src 'self' 'unsafe-inline'; "
                 "object-src 'none'; base-uri 'none'; frame-ancestors 'none'"})


def preview_error(filename, message, download_url=None, *, status_code):
    title = escape(filename)
    link = f'<p><a href="{escape(download_url)}" download>下载原文件</a></p>' if download_url else ''
    return HTMLResponse(f"""<!doctype html>
<html lang="zh-CN">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} · 文件预览</title></head>
<body><main><h1>{title}</h1><p>{escape(message)}</p>{link}</main></body></html>""",
                        status_code=status_code, headers=PREVIEW_HEADERS)


def render_text(path, filename, download_url):
    try:
        with path.open('rb') as source:
            content = source.read(materials.MAX_BYTES + 1)
    except OSError:
        return preview_error(filename, '文件暂不可用。', status_code=404)
    if len(content) > materials.MAX_BYTES:
        return preview_error(filename, '文件过大，请下载原文件。', download_url, status_code=413)
    encodings = ('utf-16', 'utf-8-sig', 'gb18030') if content.startswith((b'\xff\xfe', b'\xfe\xff')) else ('utf-8-sig', 'gb18030')
    for encoding in encodings:
        try:
            return PlainTextResponse(content.decode(encoding), headers=PREVIEW_HEADERS)
        except UnicodeDecodeError:
            continue
    return preview_error(filename, '无法识别文件编码，请另存为 UTF-8 后上传。', download_url, status_code=422)
