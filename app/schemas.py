from datetime import datetime
import re
from typing import Annotated, Optional, List, Literal
from pydantic import BaseModel, Field, ConfigDict, StringConstraints, field_validator, model_validator
from .diagrams import MessageDiagram

class Input(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)

class Login(BaseModel):
    model_config = ConfigDict(extra='forbid')
    login_name: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=200)

    @field_validator('login_name')
    @classmethod
    def trim_login(cls, value):
        if not value.strip():
            raise ValueError('账号不能为空')
        return value.strip()

class Register(BaseModel):
    # Passwords intentionally retain leading and trailing spaces.
    model_config = ConfigDict(extra='forbid')
    login_name: str = Field(min_length=3, max_length=32, pattern=r'^[a-z][a-z0-9_]*$')
    password: str = Field(min_length=8, max_length=200)

    @field_validator('login_name', mode='before')
    @classmethod
    def normalize_login(cls, value):
        return value.strip().lower() if isinstance(value, str) else value

    @field_validator('password')
    @classmethod
    def password_policy(cls, value):
        if not re.search(r'[A-Za-z]', value) or not re.search(r'[0-9]', value):
            raise ValueError('密码须为8～200位，至少包含一个英文字母和一个数字')
        return value

class Preference(Input):
    answer_style: Optional[Literal['basic', 'concise', 'detailed', 'guided', 'review']] = None
    ai_model: Optional[str] = Field(default=None, min_length=1, max_length=128)

    @model_validator(mode='after')
    def nonempty_update(self):
        if not self.model_fields_set or any(getattr(self, key) is None for key in self.model_fields_set):
            raise ValueError('请至少提供一个非空回答偏好或模型设置')
        return self

class NewConversation(Input):
    title: str = Field(default='新的学习讨论', min_length=1, max_length=160)
    course_id: Optional[int] = Field(default=None, gt=0)

class SendMessage(Input):
    content: str = Field(min_length=1, max_length=12000)
    request_id: str = Field(min_length=8, max_length=80)
    attachment_ids: List[int] = Field(default_factory=list, max_length=5)

class Tags(Input):
    knowledge_point_ids: List[int] = Field(max_length=40)

class ConfirmImport(Input):
    preview_id: str = Field(pattern=r'^[a-f0-9]{32}$')
    name: str = Field(min_length=1, max_length=160)

class Attempt(Input):
    draft_revision: Optional[str] = Field(default=None, max_length=40)
    submitted_answer: Annotated[str, StringConstraints(strip_whitespace=False, min_length=1, max_length=12000)]
    request_id: str = Field(min_length=8, max_length=80)

    @field_validator('submitted_answer')
    @classmethod
    def require_answer(cls, value):
        if not value.strip():
            raise ValueError('作答不能为空')
        return value

class ExportQuestionRef(Input):
    source: Literal['upload', 'system']
    id: int = Field(gt=0)

class QuestionExport(Input):
    course_id: int = Field(gt=0)
    questions: List[ExportQuestionRef] = Field(min_length=1, max_length=500)
    include_answers: bool = False

    @model_validator(mode='after')
    def unique_questions(self):
        keys = [(question.source, question.id) for question in self.questions]
        if len(keys) != len(set(keys)):
            raise ValueError('导出题目不能重复')
        return self

class QuestionPDF(QuestionExport):
    questions: List[ExportQuestionRef] = Field(min_length=1)
    title: str = Field(min_length=1, max_length=350)
    layout: Literal['exercise', 'answer-key', 'study-notes'] = 'exercise'
    paper: Literal['a3', 'a4', 'a5', 'b4', 'b5', 'letter'] = 'a4'
    orientation: Literal['portrait', 'landscape'] = 'portrait'
    margins: Literal['normal', 'narrow', 'wide'] = 'normal'
    font_size: int = Field(default=11, ge=9, le=18)
    page_numbers: bool = True
    preview: bool = False

class SearchArgs(Input):
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    keyword: Optional[str] = Field(default=None, max_length=200)
    knowledge_point_ids: List[int] = Field(default_factory=list, max_length=40)
    limit: int = Field(default=20, ge=1, le=20, strict=True)

    @field_validator('keyword')
    @classmethod
    def normalize_keyword(cls, value):
        if value is None:
            return None
        if '\x00' in value:
            raise ValueError('关键词不能包含空字符')
        return ' '.join(value.split()) or None

    @field_validator('start_time', 'end_time')
    @classmethod
    def aware(cls, v):
        if v and v.tzinfo is None:
            raise ValueError('时间必须包含时区，如 +08:00')
        return v

class AIAnswer(Input):
    content: str = Field(min_length=1, max_length=20000)
    knowledge_point_ids: List[int] = Field(default_factory=list, max_length=40)
    reference_ids: List[int] = Field(default_factory=list, max_length=40)
    material_reference_ids: List[int] = Field(default_factory=list, max_length=20)
    diagram: Optional[MessageDiagram] = None
