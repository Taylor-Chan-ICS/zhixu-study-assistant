"""Extract bounded text from spreadsheet attachments (CSV / XLSX).

表格本身不是正文，这里把单元格内容摊平成带表头的文本，
使其与 PDF/PPTX 等文档一样能作为参考文字喂给模型。
"""
import csv
import io
from pathlib import Path

MAX_ROWS = 1000          # 每个工作表最多读取的行数
MAX_CELLS_PER_ROW = 100  # 每行最多单元格数
MAX_TEXT = 20000         # 单个表格最终文本上限


def _decode(content):
    """优先 UTF-8（含 BOM），失败再回退 GBK，兼容 Windows 导出的 CSV。"""
    for encoding in ('utf-8-sig', 'utf-8', 'gbk'):
        try:
            return content.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise ValueError('CSV 编码无法识别，请另存为 UTF-8 后上传')


def _cell_to_text(value):
    if value is None:
        return ''
    if isinstance(value, bool):
        return 'TRUE' if value else 'FALSE'
    return str(value).strip()


def extract_csv(content):
    text = _decode(content)
    reader = csv.reader(io.StringIO(text))
    lines = []
    for row_index, row in enumerate(reader):
        if row_index >= MAX_ROWS:
            lines.append('[表格行数超过上限，后续已省略]')
            break
        cells = [cell.strip() for cell in row[:MAX_CELLS_PER_ROW]]
        if any(cells):
            lines.append(', '.join(cells))
    return '\n'.join(lines)


def extract_xlsx(content):
    try:
        from openpyxl import load_workbook
    except ImportError:
        raise RuntimeError('解析 XLSX 需要 openpyxl，请先安装依赖')
    workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    blocks = []
    for worksheet in workbook.worksheets:
        rows = []
        for row_index, row in enumerate(
                worksheet.iter_rows(max_row=MAX_ROWS, max_col=MAX_CELLS_PER_ROW, values_only=True)):
            cells = [_cell_to_text(value) for value in row]
            # 去掉尾部空单元格，避免有效内容后拖一长串空逗号
            while cells and cells[-1] == '':
                cells.pop()
            if any(cells):
                rows.append(', '.join(cells))
        if rows:
            blocks.append(f"[工作表: {worksheet.title}]\n" + '\n'.join(rows))
    workbook.close()
    return '\n\n'.join(blocks)


def extract_sheet(filename, content):
    """统一入口：按扩展名分发，返回摊平后的文本；空表报错。"""
    ext = Path(filename).suffix.lower()
    if ext == '.csv':
        text = extract_csv(content)
    elif ext == '.xlsx':
        text = extract_xlsx(content)
    else:
        raise ValueError('仅支持 CSV、XLSX 表格')
    text = text.strip()
    if not text:
        raise ValueError('表格为空，未提取到任何单元格内容')
    if len(text) > MAX_TEXT:
        text = text[:MAX_TEXT] + '\n[表格内容已截断]'
    return text
