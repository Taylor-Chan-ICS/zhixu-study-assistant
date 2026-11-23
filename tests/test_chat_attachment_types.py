"""多类型聊天附件：文档/表格/图片的上传、校验与多模态构造。"""
import io
import uuid

import pytest
from openpyxl import Workbook
from sqlalchemy import select

from app import ai, material_attachments as ma, spreadsheets
from app.models import Message

A = '/api/v1'

PNG_BYTES = b'\x89PNG\r\n\x1a\n' + b'0' * 20
JPG_BYTES = b'\xff\xd8\xff' + b'0' * 20
GIF_BYTES = b'GIF89a' + b'0' * 20
WEBP_BYTES = b'RIFF' + b'0000' + b'WEBP' + b'0' * 20


@pytest.fixture(autouse=True)
def isolated_chat_files(monkeypatch, tmp_path):
    # 把聊天附件存储目录隔离到临时目录，避免在真实 .runtime 下残留文件
    chat_dir = tmp_path / 'chat'
    chat_dir.mkdir()
    monkeypatch.setattr(ma, 'CHAT_FILES', chat_dir)
    return chat_dir


def xlsx_bytes():
    wb = Workbook()
    ws = wb.active
    ws.title = '成绩表'
    ws.append(['姓名', '成绩'])
    ws.append(['王五', 95])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def new_conversation(client):
    return client.post(A + '/conversations', json={'title': '类型测试'}).json()['id']


# ---------- 分类 ----------
@pytest.mark.parametrize('filename,kind', [
    ('a.pdf', 'document'), ('a.docx', 'document'), ('a.txt', 'document'), ('a.md', 'document'),
    ('a.csv', 'sheet'), ('a.xlsx', 'sheet'),
    ('a.png', 'image'), ('a.jpg', 'image'), ('a.jpeg', 'image'),
    ('a.gif', 'image'), ('a.webp', 'image'),
    ('a.exe', None), ('a.bat', None), ('a.zip', None),
])
def test_chat_file_kind(filename, kind):
    assert ma.chat_file_kind(filename) == kind


# ---------- 图片魔数 ----------
@pytest.mark.parametrize('filename,content', [
    ('a.png', PNG_BYTES), ('a.jpg', JPG_BYTES),
    ('a.gif', GIF_BYTES), ('a.webp', WEBP_BYTES),
])
def test_valid_image_bytes_accepts_real(filename, content):
    assert ma.valid_image_bytes(filename, content)


def test_valid_image_bytes_rejects_forged():
    # 可执行文件改个 png 扩展名
    assert not ma.valid_image_bytes('a.png', b'MZ' + b'0' * 20)
    # webp 缺少 WEBP 标记
    assert not ma.valid_image_bytes('a.webp', b'RIFF' + b'0' * 20)


# ---------- 表格提取 ----------
def test_csv_extract_utf8():
    text = spreadsheets.extract_sheet('a.csv', '姓名,成绩\n张三,90'.encode('utf-8'))
    assert '姓名, 成绩' in text and '张三, 90' in text


def test_csv_gbk_fallback():
    assert '张三' in spreadsheets.extract_sheet('a.csv', '姓名\n张三'.encode('gbk'))


def test_xlsx_extract():
    text = spreadsheets.extract_sheet('a.xlsx', xlsx_bytes())
    assert '[工作表: 成绩表]' in text and '王五, 95' in text


def test_empty_sheet_raises():
    with pytest.raises(ValueError):
        spreadsheets.extract_sheet('a.csv', b'')


# ---------- 端到端：上传路由 ----------
def test_upload_sheet_and_image_ok(client):
    cid = new_conversation(client)
    r_csv = client.post(A + f'/conversations/{cid}/attachments',
                        files={'file': ('成绩.csv', '姓名,成绩\n张三,90'.encode('utf-8'))})
    assert r_csv.status_code == 201
    r_xlsx = client.post(A + f'/conversations/{cid}/attachments',
                         files={'file': ('成绩.xlsx', xlsx_bytes())})
    assert r_xlsx.status_code == 201
    r_png = client.post(A + f'/conversations/{cid}/attachments',
                        files={'file': ('图.png', PNG_BYTES)})
    assert r_png.status_code == 201


def test_upload_forged_image_rejected(client):
    cid = new_conversation(client)
    r = client.post(A + f'/conversations/{cid}/attachments',
                    files={'file': ('图.png', b'MZ' + b'0' * 20)})
    assert r.status_code == 422


@pytest.mark.parametrize('bad', ['a.exe', 'a.bat', 'a.sh', 'a.js', 'a.msi'])
def test_dangerous_types_rejected(client, bad):
    cid = new_conversation(client)
    r = client.post(A + f'/conversations/{cid}/attachments',
                    files={'file': (bad, b'0' * 10)})
    assert r.status_code == 422


# ---------- 多模态 parts 与文档上下文 ----------
def test_image_parts_and_sheet_context(client, db):
    cid = new_conversation(client)
    img = client.post(A + f'/conversations/{cid}/attachments',
                      files={'file': ('图.png', PNG_BYTES)}).json()
    sheet = client.post(A + f'/conversations/{cid}/attachments',
                        files={'file': ('表.csv', '姓名\n张三'.encode('utf-8'))}).json()
    r = client.post(A + f'/conversations/{cid}/messages',
                    json={'content': '看看这些', 'request_id': uuid.uuid4().hex,
                          'attachment_ids': [img['id'], sheet['id']]})
    assert r.status_code == 200

    question = db.scalar(select(Message).where(
        Message.conversation_id == cid, Message.role == 'user'))

    # 图片转成多模态 input_image part
    parts = ai.chat_image_parts(db, question)
    assert len(parts) == 1 and parts[0]['type'] == 'input_image'
    assert parts[0]['image_url'].startswith('data:image/png;base64,')

    # 文档上下文只含表格文字，图片不混入文本
    docs = ai.chat_attachment_context(db, question)
    assert len(docs) == 1 and docs[0]['kind'] == 'sheet'
    assert '张三' in docs[0]['text']
