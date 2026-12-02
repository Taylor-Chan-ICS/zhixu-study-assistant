"""Paginate once for both the PDF and the browser's paper preview."""
from io import BytesIO
import re

from reportlab.lib.pagesizes import A3, A4, A5, B4, B5, LETTER, landscape
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

from .config import ROOT
from .history import TZ
from .models import now

FONT = 'QuestionPaper'
pdfmetrics.registerFont(TTFont(FONT, str(ROOT / 'web/fonts/NotoSansSC-Regular.ttf')))
PAPERS = {'a3': A3, 'a4': A4, 'a5': A5, 'b4': B4, 'b5': B5, 'letter': LETTER}
MARGINS = {'normal': 18, 'narrow': 12, 'wide': 25}
TYPE_NAMES = {
    'single_choice': '单选题', 'multiple_choice': '多选题', 'true_false': '判断题',
    'short_answer': '简答题', 'extended_answer': '综合题', 'code': '代码题',
}
TOKENS = re.compile(r'[\x21-\x7e]+|[^\S\n]+|[^\x00-\x7f]', re.UNICODE)


def wrapped_text(value, width, size, font):
    for line in value.replace('\r\n', '\n').replace('\r', '\n').expandtabs(4).split('\n'):
        current, used = '', 0
        for token in TOKENS.findall(line):
            length = pdfmetrics.stringWidth(token, font, size)
            if current and used + length > width:
                yield current.rstrip()
                current, used = '', 0
                if token.isspace():
                    continue
            if length > width:
                for character in token:
                    advance = pdfmetrics.stringWidth(character, font, size)
                    if current and used + advance > width:
                        yield current.rstrip()
                        current, used = '', 0
                    current += character
                    used += advance
            else:
                current += token
                used += length
        yield current.rstrip()


def question_pages(items, settings):
    paper = PAPERS[settings.paper]
    width, height = landscape(paper) if settings.orientation == 'landscape' else paper
    margin = MARGINS[settings.margins] * mm
    size = settings.font_size
    bottom = height - margin
    pages = [[]]
    y = margin

    def new_page():
        nonlocal y
        pages.append([])
        y = margin

    def line(text, font_size, kind='text', x=margin):
        nonlocal y
        if y + font_size * 1.55 > bottom:
            new_page()
        if text:
            pages[-1].append(dict(text=text, x=round(x, 2), y=round(y + font_size, 2),
                                  size=font_size, kind=kind))
        y += font_size * 1.55

    def paragraph(text, font_size=size, kind='text', indent=0):
        font = 'Courier' if kind == 'code' else FONT
        for part in wrapped_text(text, width - margin * 2 - indent, font_size, font):
            line(part, font_size, kind, margin + indent)

    def label(item, index):
        nonlocal y
        if y + size * 4 > bottom:
            new_page()
        paragraph(f'{index:02d}　{TYPE_NAMES.get(item["question_type"], item["question_type"])}', size, 'question-heading')
        y += 3

    def answer(item, include_points):
        nonlocal y
        if y + size * 3.6 > bottom:
            new_page()
        y += 4
        paragraph('参考答案', size - 1, 'label')
        value = item.get('answer') or '未提供'
        code = item['question_type'] == 'code' and value.isascii()
        paragraph(value, kind='code' if code else 'text', indent=9)
        if y + size * 3.3 > bottom:
            new_page()
        paragraph('解析', size - 1, 'explanation')
        paragraph(item.get('explanation') or '未提供', kind='explanation', indent=9)
        if include_points and item.get('knowledge_points'):
            paragraph('知识点　' + '、'.join(item['knowledge_points']), size - 1, 'label')

    paragraph(settings.title, size + 8, 'title')
    paragraph(f'{len(items)} 道题 · {now().astimezone(TZ):%Y-%m-%d}', size - 1, 'label')
    if settings.layout != 'study-notes':
        y += size
        paragraph('姓名 __________________　 日期 __________________', size - 1)
    y += size

    for index, item in enumerate(items, start=1):
        label(item, index)
        paragraph(item['stem'])
        options = item['options'] or {}
        if item['question_type'] == 'true_false':
            paragraph('□ 正确　　 □ 错误', indent=9)
        for key, value in options.items():
            paragraph(f'{key}. {value}', indent=9)
        if settings.layout == 'study-notes':
            answer(item, include_points=True)
        elif not options and item['question_type'] != 'true_false' and y + size * 2.1 < bottom:
            y += size * 1.35
            pages[-1].append(dict(x=round(margin, 2), y=round(y, 2),
                                  end=round(width - margin, 2), kind='rule'))
        y += size * .95

    if settings.layout == 'answer-key':
        new_page()
        paragraph('答案与解析', size + 6, 'title')
        y += size * .6
        for index, item in enumerate(items, start=1):
            label(item, index)
            answer(item, include_points=True)
            y += size * .95

    if settings.page_numbers:
        for index, page in enumerate(pages, start=1):
            number = str(index)
            page.append(dict(text=number, x=round(width - margin - pdfmetrics.stringWidth(number, FONT, 9), 2),
                             y=round(height - margin / 2, 2), size=9, kind='label'))
    return dict(width=width, height=height, pages=pages)


def render_pdf(document, title):
    buffer = BytesIO()
    width, height = document['width'], document['height']
    pdf = Canvas(buffer, pagesize=(width, height), pageCompression=1)
    pdf.setTitle(title)
    pdf.setCreator('知无不言 · 个人学习助手')
    for page in document['pages']:
        for row in page:
            x, y = row['x'], height - row['y']
            kind = row['kind']
            if kind == 'rule':
                pdf.setStrokeGray(.72)
                pdf.setLineWidth(.55)
                pdf.line(x, y, row['end'], y)
                continue
            pdf.setFillGray({'label': .30, 'explanation': .34}.get(kind, .08))
            pdf.setFont('Courier' if kind == 'code' else FONT, row['size'])
            if kind == 'question-heading':
                # Keep the regular font's glyph widths while giving the heading a heavier weight.
                pdf.saveState()
                pdf.setStrokeGray(.08)
                pdf.setLineWidth(row['size'] * .028)
                text = pdf.beginText(x, y)
                text.setTextRenderMode(2)
                text.textOut(row['text'])
                pdf.drawText(text)
                pdf.restoreState()
            else:
                pdf.drawString(x, y, row['text'])
        pdf.showPage()
    pdf.save()
    return buffer.getvalue()
