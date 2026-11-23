"""Spreadsheet previews preserve cell structure and never execute cell content."""
from openpyxl import Workbook

from app import material_table_preview as preview


ORIGINAL = '/api/v1/materials/7/original'


def test_csv_uses_a_grid_and_preserves_quoted_cell_content(tmp_path):
    path = tmp_path / 'attachment'
    path.write_bytes(('编号,说明,值\r\n01,"姓名,班级","<script>alert(1)</script>"'
                      '\r\n02,"前一行\r\n后一行",=1+1').encode('utf-8-sig'))
    response = preview.render(path, '课程 <表>.CSV', ORIGINAL)
    html = response.body.decode()
    assert response.status_code == 200
    assert response.headers['content-type'].startswith('text/html')
    assert response.headers['content-security-policy'].startswith("default-src 'none'")
    assert response.headers['cache-control'] == 'private, no-store'
    assert '<h1>课程 &lt;表&gt;.CSV</h1>' in html
    assert '<th scope="col">C</th>' in html and '<th scope="row">3</th>' in html
    assert '<td>01</td><td>姓名,班级</td>' in html
    assert '<td>前一行\r\n后一行</td><td>=1+1</td>' in html
    assert '&lt;script&gt;alert(1)&lt;/script&gt;' in html and '<script>' not in html
    assert f'href="{ORIGINAL}" download' in html


def test_legacy_csv_encoding_and_column_width_limits(tmp_path, monkeypatch):
    path = tmp_path / 'attachment'
    path.write_bytes('姓名;课程;班级\n李明;数据库;2\n王梅;数据结构;1'.encode('gbk'))
    monkeypatch.setattr(preview, 'MAX_ROWS', 2)
    monkeypatch.setattr(preview, 'MAX_COLUMNS', 2)
    response = preview.render(path, '成绩.csv', ORIGINAL)
    html = response.body.decode()
    assert response.status_code == 200
    assert '<td>李明</td><td>数据库</td>' in html
    assert '<td>班级</td>' not in html and '王梅' not in html
    assert '仅显示部分单元格' in html


def test_xlsx_opens_visible_worksheets_with_text_only_formulas(tmp_path):
    path = tmp_path / 'attachment'
    workbook = Workbook()
    first = workbook.active
    first.title = '名单'
    first['B2'] = '李明'
    second = workbook.create_sheet('习题 & 解答')
    second['A1'] = '=1+2'
    hidden = workbook.create_sheet('隐藏分表')
    hidden.sheet_state = 'hidden'
    hidden['A1'] = '隐藏内容'
    workbook.save(path)
    workbook.close()
    response = preview.render(path, '课程表.xlsx', ORIGINAL)
    html = response.body.decode()
    assert response.status_code == 200
    assert '<a href="#sheet-1">名单</a>' in html
    assert '<a href="#sheet-2">习题 &amp; 解答</a>' in html
    assert '<th scope="row">2</th><td></td><td>李明</td>' in html
    assert '<td>=1+2</td>' in html and '<td>3</td>' not in html
    assert '隐藏分表' not in html and '隐藏内容' not in html
    assert html.count('<table ') == 2


def test_malformed_and_oversized_tables_offer_download(tmp_path, monkeypatch):
    path = tmp_path / 'attachment'
    path.write_bytes(b'not a workbook')
    response = preview.render(path, '表格.xlsx', ORIGINAL)
    assert response.status_code == 422 and f'href="{ORIGINAL}" download' in response.body.decode()
    monkeypatch.setattr(preview.materials, 'MAX_BYTES', 4)
    response = preview.render(path, '表格.xlsx', ORIGINAL)
    assert response.status_code == 413 and f'href="{ORIGINAL}" download' in response.body.decode()
