from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Text, Date, DateTime, ForeignKey, UniqueConstraint, CheckConstraint, Index, Boolean
from sqlalchemy import FetchedValue, LargeBinary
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
    course_id = Column(Integer, ForeignKey('courses.id', ondelete='RESTRICT'), nullable=False)
    title = Column(String(160), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=now)
    __table_args__ = (Index('ix_conversation_course_time', 'course_id', 'created_at', 'id'),)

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

class KnowledgePoint(Base):
    __tablename__ = 'knowledge_points'
    catalog_number = Column(Integer)
    manually_edited = Column(Boolean, nullable=False, default=False)
    textbook_generated = Column(Boolean, nullable=False, default=False, server_default='false')
    id = Column(Integer, primary_key=True)
    course_id = Column(Integer, ForeignKey('courses.id', ondelete='RESTRICT'), nullable=False)
    name = Column(String(100), nullable=False)
    chapter = Column(String(100), nullable=False)
    aliases = Column(JSONB, nullable=False, default=list)
    description = Column(Text, nullable=False, default='')
    __table_args__ = (UniqueConstraint('course_id', 'name'),
                      UniqueConstraint('course_id', 'catalog_number', name='uq_course_catalog_number'))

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
    course_id = Column(Integer, ForeignKey('courses.id', ondelete='RESTRICT'), nullable=False)
    name = Column(String(160), nullable=False)
    source_filename = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=now)
    __table_args__ = (Index('ix_bank_course_time', 'course_id', 'created_at', 'id'),)


class QuestionBankImport(Base):
    __tablename__ = 'question_bank_imports'
    bank_id = Column(Integer, ForeignKey('question_banks.id', ondelete='CASCADE'), primary_key=True, autoincrement=False)
    user_id = Column(Integer, ForeignKey('users.id', ondelete='RESTRICT'), nullable=False)
    import_request_id = Column(String(80), nullable=False)
    __table_args__ = (UniqueConstraint('user_id', 'import_request_id', name='uq_bank_import_request'),)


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
    material_id = Column(Integer, ForeignKey('materials.id', ondelete='RESTRICT'))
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
    __table_args__ = (UniqueConstraint('course_id', 'request_id'),
        CheckConstraint("kind IN ('material','memory','quiz','classify','book_outline','book_notes') "
                        "AND (kind NOT IN ('classify','book_outline','book_notes') OR material_id IS NOT NULL)",
                        name='study_tasks_kind_check'),
        CheckConstraint("status IN ('pending','running','success','failed')"),)

class KnowledgeEvidence(Base):
    __tablename__ = 'knowledge_evidence'
    id = Column(Integer, primary_key=True)
    knowledge_point_id = Column(Integer, ForeignKey('knowledge_points.id', ondelete='RESTRICT'), nullable=False, index=True)
    task_id = Column(Integer, ForeignKey('study_tasks.id', ondelete='RESTRICT'), nullable=False, index=True)
    message_id = Column(Integer, ForeignKey('messages.id', ondelete='SET NULL'))
    chunk_id = Column(Integer, ForeignKey('material_chunks.id', ondelete='RESTRICT'))
    source_snapshot = Column(Text, nullable=False)
    keywords = Column(JSONB, nullable=False, default=list)

class AssessmentQuestion(Base):
    __tablename__ = 'assessment_questions'
    practice_draft = Column(JSONB(none_as_null=True))
    draft_file = deferred(Column(LargeBinary))
    id = Column(Integer, primary_key=True)
    task_id = Column(Integer, ForeignKey('study_tasks.id', ondelete='RESTRICT'), nullable=False, index=True)
    position = Column(Integer, nullable=False)
    question_type = Column(String(24), nullable=False)
    stem = Column(Text, nullable=False)
    options = Column(JSONB)
    answer = Column(Text, nullable=False)
    explanation = Column(Text, nullable=False)
    topic_entries = relationship("AssessmentQuestionTopic", order_by="AssessmentQuestionTopic.position",
                                 cascade="all, delete-orphan", passive_deletes=True, lazy="selectin")
    sources = Column(JSONB, nullable=False, default=list)
    __table_args__ = (UniqueConstraint('task_id', 'position'),
        CheckConstraint("question_type IN ('single_choice','multiple_choice','true_false','short_answer','extended_answer','code')"),)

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
    conversation_id = Column(Integer, ForeignKey('conversations.id', ondelete='CASCADE'),
                             nullable=False, index=True)
    # Nullable while staged, filled once the message is persisted.
    message_id = Column(Integer, ForeignKey('messages.id', ondelete='CASCADE'),
                        nullable=True, index=True)
    filename = Column(String(255), nullable=False)
    storage_key = Column(String(80), nullable=False, unique=True)
    checksum = Column(String(64), nullable=False)
    size = Column(Integer, nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=now)
    __table_args__ = (CheckConstraint('size > 0', name='ck_chat_attachment_size'),)


class GrowthInterval(Base):
    __tablename__ = 'growth_intervals'
    course_id = Column(Integer, ForeignKey('courses.id', ondelete='CASCADE'), nullable=True)
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    started_at = Column(DateTime(timezone=True), nullable=False)
    ended_at = Column(DateTime(timezone=True), nullable=False)
    __table_args__ = (Index('ix_growth_interval_end', 'user_id', 'ended_at'),
                      CheckConstraint('ended_at > started_at', name='ck_growth_interval_order'))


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
