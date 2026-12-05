"""Read-only, bounded browser previews of course spreadsheet attachments."""
import csv
from dataclasses import dataclass
from html import escape
from io import BytesIO, StringIO
from pathlib import Path
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile, ZipFile
from zlib import error as InflateError

from fastapi.responses import HTMLResponse
from openpyxl import load_workbook
from openpyxl.utils.cell import get_column_letter
from openpyxl.utils.exceptions import InvalidFileException
from openpyxl.worksheet.formula import ArrayFormula, DataTableFormula

from . import materials, spreadsheets


SHEET_EXTENSIONS = {'.csv', '.xlsx'}
MAX_ROWS = 250
MAX_COLUMNS = 50
MAX_SHEETS = 12
MAX_CELL_CHARS = 1600
MAX_TEXT_CHARS = 180000
MAX_UNPACKED_BYTES = 64 * 1024 * 1024


@dataclass
class SheetPreview:
    name: str
    rows: list
    truncated: bool = False


def _display(value):
    if value is None:
        return ''
    if isinstance(value, ArrayFormula):
        return value.text or ''
    if isinstance(value, DataTableFormula):
        return '数据表公式'
    if isinstance(value, bool):
        return 'TRUE' if value else 'FALSE'
    return str(value)


def _grid(name, records, text_limit, *, trim_empty=False):
    sheet = SheetPreview(name, [])
    remaining = text_limit
    for row_number, record in enumerate(records):
        if row_number == MAX_ROWS:
            sheet.truncated |= not trim_empty or any(value is not None for value in record)
            break
        values = list(record[:MAX_COLUMNS])
        sheet.truncated |= len(record) > MAX_COLUMNS and (not trim_empty or any(
            value is not None for value in record[MAX_COLUMNS:]
        ))
        if trim_empty:
            while values and values[-1] is None:
                values.pop()
        row = []
        for value in values:
            value = _display(value)
            limit = min(MAX_CELL_CHARS, remaining)
            sheet.truncated |= len(value) > limit
            row.append(value[:limit])
            remaining -= len(row[-1])
            if not remaining:
                break
        sheet.rows.append(row)
        if not remaining:
            sheet.truncated = True
            break
    if trim_empty:
        while sheet.rows and not sheet.rows[-1]:
            sheet.rows.pop()
    return sheet


def _csv_sheets(content):
    if content.startswith((b'\xff\xfe', b'\xfe\xff')):
        text = content.decode('utf-16')
    else:
        text = spreadsheets._decode(content)
    try:
        delimiter = csv.Sniffer().sniff(text[:8192], delimiters=',;\t').delimiter
    except csv.Error:
        delimiter = ','
    rows = csv.reader(StringIO(text, newline=''), delimiter=delimiter, strict=True)
    return [_grid('CSV 表格', rows, MAX_TEXT_CHARS)], False


def _xlsx_sheets(content):
    stream = BytesIO(content)
    with ZipFile(stream) as archive:
        entries = archive.infolist()
        if len(entries) > 5000 or sum(entry.file_size for entry in entries) > MAX_UNPACKED_BYTES:
            raise OverflowError
    stream.seek(0)
    workbook = load_workbook(stream, read_only=True, data_only=False, keep_links=False)
    try:
        visible = [sheet for sheet in workbook.worksheets if sheet.sheet_state == 'visible']
        selected = visible[:MAX_SHEETS]
        text_limit = MAX_TEXT_CHARS // max(1, len(selected))
        previews = []
        for worksheet in selected:
            records = worksheet.iter_rows(max_row=MAX_ROWS + 1, max_col=MAX_COLUMNS + 1, values_only=True)
            sheet = _grid(worksheet.title, records, text_limit, trim_empty=True)
            sheet.truncated |= ((worksheet.max_row or 0) > MAX_ROWS
                                or (worksheet.max_column or 0) > MAX_COLUMNS)
            previews.append(sheet)
        return previews, len(visible) > MAX_SHEETS
    finally:
        workbook.close()


def _table(sheet, index):
    width = max((len(row) for row in sheet.rows), default=0)
    if width:
        columns = ''.join(f'<th scope="col">{get_column_letter(i)}</th>' for i in range(1, width + 1))
        rows = []
        for number, row in enumerate(sheet.rows, 1):
            cells = ''.join(f'<td>{escape(cell)}</td>' for cell in row)
            cells += '<td></td>' * (width - len(row))
            rows.append(f'<tr><th scope="row">{number}</th>{cells}</tr>')
        body = (f'<div class="grid" role="region" aria-labelledby="sheet-title-{index}" tabindex="0">'
                f'<table aria-labelledby="sheet-title-{index}"><thead><tr><th scope="col">#</th>{columns}</tr></thead>'
                f'<tbody>{"".join(rows)}</tbody></table></div>')
    else:
        body = '<p>空表</p>'
    limited = '<p>仅显示部分单元格，完整内容可下载查看。</p>' if sheet.truncated else ''
    return (f'<section id="sheet-{index}"><h2 id="sheet-title-{index}">{escape(sheet.name)}</h2>'
            f'{body}{limited}</section>')


def _page(filename, download_url, sheets=(), message='', status_code=200):
    title = escape(filename)
    sheet_links = ''
    if len(sheets) > 1:
        links = ''.join(f'<a href="#sheet-{i}">{escape(sheet.name)}</a>' for i, sheet in enumerate(sheets, 1))
        sheet_links = f'<nav aria-label="工作表">{links}</nav>'
    contents = ''.join(_table(sheet, i) for i, sheet in enumerate(sheets, 1))
    notice = f'<p role="status">{escape(message)}</p>' if message else ''
    return HTMLResponse(f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{title} · 表格预览</title>
  <style>
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; background: #eef2f7; color: #23354c; font: 15px/1.5 system-ui, sans-serif; }}
    main {{ max-width: 1280px; margin: auto; padding: clamp(12px, 3vw, 32px); }}
    header, section {{ background: white; border: 1px solid #d9e2ec; border-radius: 10px; padding: 14px; margin-bottom: 12px; }}
    header, nav {{ display: flex; flex-wrap: wrap; align-items: baseline; gap: 8px 18px; }}
    header {{ justify-content: space-between; }}
    h1 {{ margin: 0; font-size: clamp(1.15rem, 4vw, 1.55rem); overflow-wrap: anywhere; }}
    h2 {{ margin: 0 0 8px; font-size: 1rem; }}
    nav {{ margin: 12px 0; }}
    a {{ color: #234f84; }}
    .grid {{ overflow: auto; max-height: 68vh; border: 1px solid #d9e2ec; }}
    table {{ border-spacing: 0; width: max-content; min-width: 100%; }}
    th, td {{ border-right: 1px solid #d9e2ec; border-bottom: 1px solid #d9e2ec; padding: 5px 9px; vertical-align: top; }}
    th {{ background: #edf2f8; color: #344b66; text-align: center; }}
    thead th {{ position: sticky; top: 0; z-index: 2; }}
    th:first-child {{ position: sticky; left: 0; }}
    thead th:first-child {{ z-index: 3; }}
    td {{ min-width: 100px; max-width: 420px; white-space: pre-wrap; overflow-wrap: anywhere; }}
    @media (max-width: 800px) {{
      header a, nav a {{ display: inline-flex; align-items: center; min-height: 44px; }}
      .grid {{ overscroll-behavior-inline: contain; }}
    }}
  </style>
</head>
<body><main>
  <header><h1>{title}</h1><a href="{escape(download_url)}" download>下载原文件 ↓</a></header>
  {sheet_links}{contents}{notice}
</main></body>
</html>""", status_code=status_code, headers={
        'Cache-Control': 'private, no-store',
        'Content-Security-Policy': "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; "
                                   "form-action 'none'; frame-ancestors 'none'",
    })


def render(path: Path, filename: str, download_url: str) -> HTMLResponse:
    suffix = Path(filename).suffix.lower()
    if suffix not in SHEET_EXTENSIONS:
        return _page(filename, download_url, message='此文件无法按表格打开。', status_code=415)
    try:
        with path.open('rb') as source:
            content = source.read(materials.MAX_BYTES + 1)
        if len(content) > materials.MAX_BYTES:
            raise OverflowError
        sheets, truncated = (_csv_sheets if suffix == '.csv' else _xlsx_sheets)(content)
    except OverflowError:
        return _page(filename, download_url, message='表格过大，请下载原文件查看。', status_code=413)
    except OSError:
        return _page(filename, download_url, message='文件暂不可用。', status_code=404)
    except (BadZipFile, csv.Error, EOFError, InflateError, InvalidFileException, IndexError,
            KeyError, ParseError, RuntimeError, SyntaxError, TypeError, ValueError):
        return _page(filename, download_url, message='无法读取表格，请检查文件后重新上传。', status_code=422)
    message = '仅显示部分工作表。' if truncated else '空表' if not sheets else ''
    return _page(filename, download_url, sheets, message=message)
