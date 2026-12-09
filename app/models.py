from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Text, Date, DateTime, ForeignKey, UniqueConstraint, CheckConstraint, Index, Boolean
from sqlalchemy import FetchedValue, LargeBinary, func, select
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.orm import deferred, relationship
from sqlalchemy.dialects.postgresql import JSONB
from .db import Base

def now():
    return datetime.now(timezone.utc)

class User(Base):
    __tablename__ = 'users'
    id = Column(Integer, primary_key=True)
    login_name = Column(String(64), nullable=False, unique=True)
    password_hash = Column(Text, nullable=False)
    answer_style = Column(String(16), nullable=False, default='basic')
    ai_model = Column(String(128), nullable=True)
    __table_args__ = (CheckConstraint("answer_style IN ('basic','concise','detailed','guided','review')", name='ck_users_answer_style'),)

class Course(Base):
    __tablename__ = 'courses'
    user_id = Column(Integer, ForeignKey('users.id', ondelete='RESTRICT'), nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=now)
    id = Column(Integer, primary_key=True)
    name = Column(String(160), nullable=False)
    description = Column(Text, nullable=False, default='')

class Conversation(Base):
    __tablename__ = 'conversations'
    id = Column(Integer, primary_key=True)
    course_id = Column(Integer, ForeignKey('courses.id', ondelete='RESTRICT'), nullable=False, index=True)
    title = Column(String(160), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=now)

class Message(Base):
    __tablename__ = 'messages'
    id = Column(Integer, primary_key=True)
    conversation_id = Column(Integer, ForeignKey('conversations.id', ondelete='CASCADE'), nullable=False)
    role = Column(String(16), nullable=False)
    content = Column(Text, nullable=False)
    status = Column(String(16), nullable=False, default='success')
    reply_to_id = Column(Integer, ForeignKey('messages.id', ondelete='CASCADE'))
    request_id = Column(String(80))
    generation_token = Column(String(64))
    error = Column(Text)
    mode = Column(String(16))
    tool_trace = Column(JSONB)
    created_at = Column(DateTime(timezone=True), nullable=False, default=now)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=now, onupdate=now)
    __table_args__ = (
        UniqueConstraint('conversation_id', 'request_id'),
        UniqueConstraint('reply_to_id'),
        CheckConstraint("role IN ('user','assistant')"),
        CheckConstraint("status IN ('pending','success','failed')"),
        Index('ix_message_time', 'conversation_id', 'created_at', 'id'),
    )

class PresetKnowledgeContent(Base):
    __tablename__ = 'preset_knowledge_contents'
    id = Column(String(64), primary_key=True)
    chapter = Column(String(100), nullable=False)
    aliases = Column(JSONB, nullable=False)
    description = Column(Text, nullable=False)


class KnowledgePoint(Base):
    __tablename__ = 'knowledge_points'
    catalog_number = Column(Integer)
    manually_edited = Column(Boolean, nullable=False, default=False)
    textbook_generated = Column(Boolean, nullable=False, default=False, server_default='false')
    id = Column(Integer, primary_key=True)
    course_id = Column(Integer, ForeignKey('courses.id', ondelete='RESTRICT'), nullable=False)
    name = Column(String(100), nullable=False)
    preset_content_id = Column(String(64), ForeignKey('preset_knowledge_contents.id', ondelete='RESTRICT'))
    preset_content = relationship(PresetKnowledgeContent, lazy='joined')
    local_chapter = Column(String(100))
    local_aliases = Column(JSONB(none_as_null=True))
    local_description = Column(Text)
    __table_args__ = (
        UniqueConstraint('course_id', 'name'),
        UniqueConstraint('course_id', 'catalog_number', name='uq_course_catalog_number'),
        CheckConstraint(
            '(catalog_number IS NULL AND preset_content_id IS NULL AND local_chapter IS NOT NULL '
            'AND local_aliases IS NOT NULL AND local_description IS NOT NULL) OR '
            '(catalog_number IS NOT NULL AND preset_content_id IS NOT NULL AND local_chapter IS NULL '
            'AND local_aliases IS NULL AND local_description IS NULL)', name='ck_knowledge_point_content'),
    )

    def __init__(self, **kwargs):
        if kwargs.get('preset_content_id') is None and kwargs.get('preset_content') is None:
            kwargs.setdefault('aliases', [])
            kwargs.setdefault('description', '')
        super().__init__(**kwargs)

    @hybrid_property
    def aliases(self):
        return self.preset_content.aliases if self.preset_content else self.local_aliases

    @aliases.setter
    def aliases(self, value):
        self.local_aliases = value

    @aliases.expression
    def aliases(cls):
        preset = select(PresetKnowledgeContent.aliases).where(PresetKnowledgeContent.id == cls.preset_content_id)
        return func.coalesce(cls.local_aliases, preset.correlate_except(PresetKnowledgeContent).scalar_subquery())

    @property
    def chapter(self):
        return self.preset_content.chapter if self.preset_content else self.local_chapter

    @chapter.setter
    def chapter(self, value):
        self.local_chapter = value

    @property
    def description(self):
        return self.preset_content.description if self.preset_content else self.local_description

    @description.setter
    def description(self, value):
        self.local_description = value

class MessageKnowledgePoint(Base):
    __tablename__ = 'message_knowledge_points'
    message_id = Column(Integer, ForeignKey('messages.id', ondelete='CASCADE'), primary_key=True)
    knowledge_point_id = Column(Integer, ForeignKey('knowledge_points.id', ondelete='RESTRICT'), primary_key=True)
    source = Column(String(16), nullable=False)
    __table_args__ = (CheckConstraint("source IN ('ai','manual')"), Index('ix_message_kp', 'knowledge_point_id', 'message_id'))

class MessageReference(Base):
    __tablename__ = 'message_references'
    answer_message_id = Column(Integer, ForeignKey('messages.id', ondelete='CASCADE'), primary_key=True)
    source_message_id = Column(Integer, ForeignKey('messages.id', ondelete='CASCADE'), primary_key=True)
    __table_args__ = (CheckConstraint('answer_message_id <> source_message_id'),)

class QuestionBank(Base):
    __tablename__ = 'question_banks'
    id = Column(Integer, primary_key=True)
    course_id = Column(Integer, ForeignKey('courses.id', ondelete='RESTRICT'), nullable=False, index=True)
    name = Column(String(160), nullable=False)
    source_filename = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=now)

class QuestionBankImport(Base):
    __tablename__ = 'question_bank_imports'
    user_id = Column(Integer, ForeignKey('users.id', ondelete='RESTRICT'), primary_key=True)
    request_id = Column(String(80), primary_key=True)
    bank_id = Column(Integer, ForeignKey('question_banks.id', ondelete='CASCADE'), nullable=False, unique=True)

class Question(Base):
    __tablename__ = 'questions'
    practice_draft = Column(JSONB(none_as_null=True))
    draft_file = deferred(Column(LargeBinary))
    id = Column(Integer, primary_key=True)
    bank_id = Column(Integer, ForeignKey('question_banks.id', ondelete='CASCADE'), nullable=False)
    question_type = Column(String(24), nullable=False)
    stem = Column(Text, nullable=False)
    options = Column(JSONB)
    answer = Column(Text)
    explanation = Column(Text)
    __table_args__ = (CheckConstraint("question_type IN ('single_choice','multiple_choice','true_false','short_answer','extended_answer','code')"), Index('ix_question_type', 'bank_id', 'question_type'))

class QuestionKnowledgePoint(Base):
    __tablename__ = 'question_knowledge_points'
    question_id = Column(Integer, ForeignKey('questions.id', ondelete='CASCADE'), primary_key=True)
    knowledge_point_id = Column(Integer, ForeignKey('knowledge_points.id', ondelete='RESTRICT'), primary_key=True)
    source = Column(String(16), nullable=False, default='upload')
    __table_args__ = (CheckConstraint("source IN ('upload','manual')"), Index('ix_question_kp', 'knowledge_point_id', 'question_id'))

class AnswerAttempt(Base):
    __tablename__ = 'answer_attempts'
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey('users.id', ondelete='RESTRICT'), nullable=False)
    question_id = Column(Integer, ForeignKey('questions.id', ondelete='RESTRICT'), nullable=False)
    submitted_answer = Column(Text, nullable=False)
    is_correct = Column(Boolean, nullable=True)
    grading = Column(JSONB)
    request_id = Column(String(80), nullable=False)
    answered_at = Column(DateTime(timezone=True), nullable=False, default=now)
    __table_args__ = (UniqueConstraint('user_id', 'request_id'), Index('ix_attempt_history', 'user_id', 'question_id', 'answered_at'))

class Material(Base):
    __tablename__ = 'materials'
    id = Column(Integer, primary_key=True)
    course_id = Column(Integer, ForeignKey('courses.id', ondelete='RESTRICT'), nullable=False, index=True)
    filename = Column(String(255), nullable=False)
    storage_key = Column(String(80), nullable=False, unique=True)
    checksum = Column(String(64), nullable=False)
    size = Column(Integer, nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=now)
    display_name = Column(String(255))
    category = Column(String(16))
    category_source = Column(String(16), nullable=False, server_default='rule')
    classification_request_id = Column(String(80))
    __table_args__ = (
        UniqueConstraint('course_id', 'checksum'),
        CheckConstraint("category IN ('slides','classwork','lab','textbook','other')", name='materials_category_check'),
        CheckConstraint("category_source IN ('rule','ai','manual') AND (category_source = 'rule' OR category IS NOT NULL)",
                        name='materials_category_source_check'),
    )

class RemovedBuiltinMaterial(Base):
    __tablename__ = 'removed_builtin_materials'
    course_id = Column(Integer, ForeignKey('courses.id', ondelete='CASCADE'), primary_key=True)
    source_id = Column(Text, primary_key=True)

class MaterialChunk(Base):
    __tablename__ = 'material_chunks'
    id = Column(Integer, primary_key=True)
    material_id = Column(Integer, ForeignKey('materials.id', ondelete='CASCADE'), nullable=False, index=True)
    position = Column(Integer, nullable=False)
    location = Column(String(120), nullable=False)
    content = Column(Text, nullable=False)
    __table_args__ = (UniqueConstraint('material_id', 'position'),)

class StudyTask(Base):
    __tablename__ = 'study_tasks'
    id = Column(Integer, primary_key=True)
    course_id = Column(Integer, ForeignKey('courses.id', ondelete='RESTRICT'), nullable=False, index=True)
    kind = Column(String(16), nullable=False)
    status = Column(String(16), nullable=False, default='pending')
    request_id = Column(String(80), nullable=False)
    parameters = Column(JSONB, nullable=False, default=dict)
    result = Column(JSONB, nullable=False, default=dict)
    progress = Column(Integer, nullable=False, default=0)
    token = Column(String(64))
    error = Column(Text)
    mode = Column(String(16), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=now)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=now, onupdate=now)
    material_link = relationship('StudyTaskMaterial', uselist=False, cascade='all, delete-orphan', passive_deletes=True)
    __table_args__ = (UniqueConstraint('course_id', 'request_id'),
        CheckConstraint("kind IN ('material','memory','quiz','classify','book_outline','book_notes')",
                        name='study_tasks_kind_check'),
        CheckConstraint("status IN ('pending','running','success','failed')"),)

    @hybrid_property
    def material_id(self):
        return self.material_link.material_id if self.material_link is not None else None

    @material_id.setter
    def material_id(self, value):
        if value is None:
            self.material_link = None
        elif self.material_link is None:
            self.material_link = StudyTaskMaterial(material_id=value)
        else:
            self.material_link.material_id = value

    @material_id.expression
    def material_id(cls):
        return (select(StudyTaskMaterial.material_id).where(StudyTaskMaterial.task_id == cls.id)
                .correlate_except(StudyTaskMaterial).scalar_subquery())


class StudyTaskMaterial(Base):
    __tablename__ = 'study_task_materials'
    task_id = Column(Integer, ForeignKey('study_tasks.id', ondelete='CASCADE'), primary_key=True)
    material_id = Column(Integer, ForeignKey('materials.id', ondelete='RESTRICT'), nullable=False, index=True)


class KnowledgeEvidenceSource(Base):
    __tablename__ = 'knowledge_evidence_sources'
    id = Column(Integer, primary_key=True)
    task_id = Column(Integer, ForeignKey('study_tasks.id', ondelete='RESTRICT'), nullable=False, index=True)
    message_id = Column(Integer, ForeignKey('messages.id', ondelete='SET NULL'))
    chunk_id = Column(Integer, ForeignKey('material_chunks.id', ondelete='RESTRICT'), index=True)
    source_snapshot = Column(Text, nullable=False)


class KnowledgeEvidence(Base):
    __tablename__ = 'knowledge_evidence'
    id = Column(Integer, primary_key=True)
    knowledge_point_id = Column(Integer, ForeignKey('knowledge_points.id', ondelete='RESTRICT'), nullable=False, index=True)
    source_id = Column(Integer, ForeignKey('knowledge_evidence_sources.id', ondelete='CASCADE'), nullable=False, index=True)
    source = relationship(KnowledgeEvidenceSource, lazy='joined', innerjoin=True)
    keywords = Column(JSONB, nullable=False, default=list)

    def __init__(self, *, task_id=None, message_id=None, chunk_id=None, source_snapshot=None, **kwargs):
        if task_id is not None:
            kwargs['source'] = KnowledgeEvidenceSource(task_id=task_id, message_id=message_id,
                                                       chunk_id=chunk_id, source_snapshot=source_snapshot)
        super().__init__(**kwargs)

    @hybrid_property
    def task_id(self):
        return self.source.task_id

    @task_id.expression
    def task_id(cls):
        return (select(KnowledgeEvidenceSource.task_id).where(KnowledgeEvidenceSource.id == cls.source_id)
                .correlate_except(KnowledgeEvidenceSource).scalar_subquery())

    @property
    def message_id(self):
        return self.source.message_id

    @property
    def chunk_id(self):
        return self.source.chunk_id

    @property
    def source_snapshot(self):
        return self.source.source_snapshot

class AssessmentQuestion(Base):
    __tablename__ = 'assessment_questions'
    practice_draft = Column(JSONB(none_as_null=True))
    draft_file = deferred(Column(LargeBinary))
    id = Column(Integer, primary_key=True)
    task_id = Column(Integer, ForeignKey('study_tasks.id', ondelete='RESTRICT'), nullable=False, index=True)
    position = Column(Integer, nullable=False)
    _question_type = Column('question_type', String(24))
    task = relationship(StudyTask)
    stem = Column(Text, nullable=False)
    options = Column(JSONB)
    answer = Column(Text, nullable=False)
    explanation = Column(Text, nullable=False)
    topic_entries = relationship("AssessmentQuestionTopic", order_by="AssessmentQuestionTopic.position",
                                 cascade="all, delete-orphan", passive_deletes=True, lazy="selectin")
    sources = Column(JSONB, nullable=False, default=list)
    __table_args__ = (UniqueConstraint('task_id', 'position'),
        CheckConstraint("question_type IN ('single_choice','multiple_choice','true_false','short_answer','extended_answer','code')"),)

    @hybrid_property
    def question_type(self):
        if self._question_type is not None:
            return self._question_type
        return self.task.parameters['question_type']

    @question_type.setter
    def question_type(self, value):
        self._question_type = value

    @question_type.expression
    def question_type(cls):
        task_type = (select(StudyTask.parameters['question_type'].astext)
                     .where(StudyTask.id == cls.task_id)
                     .correlate_except(StudyTask).scalar_subquery())
        return func.coalesce(cls._question_type, task_type)

    @property
    def knowledge_points(self):
        """The original ordered annotation labels used by exam and export responses."""
        return [entry.label_snapshot for entry in self.topic_entries]

    @knowledge_points.setter
    def knowledge_points(self, labels):
        self.topic_entries = [AssessmentQuestionTopic(position=i, label_snapshot=label, knowledge_point_id=None)
                              for i, label in enumerate(labels, 1)]


class AssessmentQuestionTopic(Base):
    __tablename__ = 'assessment_question_topics'
    question_id = Column(Integer, ForeignKey('assessment_questions.id', ondelete='CASCADE'), primary_key=True)
    position = Column(Integer, primary_key=True)
    label_snapshot = Column(Text, nullable=False)
    # The insert trigger resolves labels within the question's course.
    knowledge_point_id = Column(Integer, ForeignKey('knowledge_points.id', ondelete='SET NULL'),
                                server_default=FetchedValue())
    __table_args__ = (CheckConstraint('position > 0', name='ck_assessment_topic_position'),
                      Index('ix_assessment_topic_point', 'knowledge_point_id', 'question_id'))


class AssessmentAttempt(Base):
    __tablename__ = 'assessment_attempts'
    id = Column(Integer, primary_key=True)
    question_id = Column(Integer, ForeignKey('assessment_questions.id', ondelete='RESTRICT'), nullable=False, index=True)
    submitted_answer = Column(Text, nullable=False)
    is_correct = Column(Boolean)
    grading = Column(JSONB)
    request_id = Column(String(80), nullable=False)
    answered_at = Column(DateTime(timezone=True), nullable=False, default=now)
    __table_args__ = (UniqueConstraint('question_id', 'request_id'),)


class ChatAttachment(Base):
    """Files uploaded with a chat question; kept separate from course materials."""
    __tablename__ = 'chat_attachments'
    id = Column(Integer, primary_key=True)
    staged_conversation_id = Column(Integer, ForeignKey('conversations.id', ondelete='CASCADE'), index=True)
    message_id = Column(Integer, ForeignKey('messages.id', ondelete='CASCADE'),
                        nullable=True, index=True)
    filename = Column(String(255), nullable=False)
    storage_key = Column(String(80), nullable=False, unique=True)
    checksum = Column(String(64), nullable=False)
    size = Column(Integer, nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=now)
    message = relationship(Message)
    __table_args__ = (CheckConstraint('size > 0', name='ck_chat_attachment_size'),
                      CheckConstraint('(staged_conversation_id IS NULL) <> (message_id IS NULL)',
                                      name='ck_chat_attachment_owner'))

    @property
    def conversation_id(self):
        if self.message_id is None:
            return self.staged_conversation_id
        return self.message.conversation_id if self.message is not None else None


class GrowthInterval(Base):
    __tablename__ = 'growth_intervals'
    course_id = Column(Integer, ForeignKey('courses.id', ondelete='CASCADE'), nullable=True)
    id = Column(Integer, primary_key=True)
    legacy_user_id = Column(Integer, ForeignKey('users.id', ondelete='CASCADE'))
    started_at = Column(DateTime(timezone=True), nullable=False)
    ended_at = Column(DateTime(timezone=True), nullable=False)
    course = relationship(Course)
    __table_args__ = (Index('ix_growth_interval_course_end', 'course_id', 'ended_at'),
                      Index('ix_growth_interval_legacy_user_end', 'legacy_user_id', 'ended_at'),
                      CheckConstraint('ended_at > started_at', name='ck_growth_interval_order'),
                      CheckConstraint('(legacy_user_id IS NULL) <> (course_id IS NULL)',
                                      name='ck_growth_interval_owner'))

    @hybrid_property
    def user_id(self):
        return self.legacy_user_id if self.course_id is None else self.course.user_id

    @user_id.expression
    def user_id(cls):
        owner = select(Course.user_id).where(Course.id == cls.course_id).correlate_except(Course).scalar_subquery()
        return func.coalesce(cls.legacy_user_id, owner)


class GrowthTodo(Base):
    __tablename__ = 'growth_todos'
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    day = Column(Date, nullable=False)
    title = Column(String(140), nullable=False)
    done = Column(Boolean, nullable=False, default=False)
    request_id = Column(String(80), nullable=False)
    __table_args__ = (Index('ix_growth_todo_day', 'user_id', 'day'),
                      UniqueConstraint('user_id', 'request_id', name='uq_growth_todo_request'))


class GrowthPlan(Base):
    __tablename__ = 'growth_course_plans'
    course_id = Column(Integer, ForeignKey('courses.id', ondelete='CASCADE'), primary_key=True)
    day = Column(Date, primary_key=True)
    generated_at = Column(DateTime(timezone=True), nullable=False)
    mode = Column(String(16), nullable=False)
    items = Column(JSONB, nullable=False)
