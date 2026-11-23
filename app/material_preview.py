"""Serve original text files and file preview errors in a browser tab."""
from html import escape
from secrets import token_urlsafe

from fastapi.responses import HTMLResponse, PlainTextResponse

from . import materials

TEXT_EXTENSIONS = {'.txt', '.md'}
PREVIEW_HEADERS = {
    'Content-Security-Policy': "default-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
    'Cache-Control': 'private, no-store',
}


def preparing_office(filename, preview_url, download_url):
    nonce = token_urlsafe(24)
    title = escape(filename)
    preview = escape(preview_url)
    download = escape(download_url)
    return HTMLResponse(f"""<!doctype html>
<html lang="zh-CN">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} · 文件预览</title>
<style nonce="{nonce}">
  body {{ margin: 32px auto; padding: 0 20px; max-width: 720px; font: 16px/1.6 system-ui; color: #253b55; }}
  h1 {{ font-size: 1.35rem; overflow-wrap: anywhere; }}
</style></head>
<body><main><h1>{title}</h1>
<p role="status">正在生成预览。首次打开大型课件可能需要几分钟。</p>
<p><a href="{download}" download>下载原文件</a></p>
<p><a id="open-file" href="{preview}" hidden>打开预览</a></p>
<noscript><a href="{preview}">继续打开预览</a></noscript>
</main>
<script nonce="{nonce}">
  const link = document.querySelector('#open-file');
  const status = document.querySelector('[role="status"]');
  const prepare = new URL(link.href);
  prepare.searchParams.set('prepare', 'true');
  fetch(prepare).then(response => {{
    if (!response.ok) throw new Error('Preview unavailable');
    status.textContent = '预览已生成。';
    link.hidden = false;
    location.replace(link.href);
  }}).catch(() => {{
    status.textContent = '暂时无法生成预览。可以重试或下载原文件。';
    link.textContent = '重试';
    link.href = location.href;
    link.hidden = false;
  }});
</script>
</body></html>""", headers={
        **PREVIEW_HEADERS,
        'Content-Security-Policy': PREVIEW_HEADERS['Content-Security-Policy']
        + f"; connect-src 'self'; script-src 'nonce-{nonce}'; style-src 'nonce-{nonce}'",
    })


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
