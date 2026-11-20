"""A: cross-table integrity and required business checks, without extra tables."""
from alembic import op

revision = '002'
down_revision = '001'
branch_labels = None
depends_on = None

INTEGRITY_SQL = r"""
ALTER TABLE messages ADD CONSTRAINT ck_message_reply_role CHECK (
 (role = 'user' AND reply_to_id IS NULL) OR (role = 'assistant' AND reply_to_id IS NOT NULL));
ALTER TABLE messages ADD CONSTRAINT ck_message_nonempty CHECK (length(trim(content)) > 0);
ALTER TABLE questions ADD CONSTRAINT ck_stem_nonempty CHECK (length(trim(stem)) > 0);
ALTER TABLE questions ADD CONSTRAINT ck_options_shape CHECK (
 (question_type IN ('single_choice','multiple_choice') AND options IS NOT NULL AND jsonb_typeof(options) = 'object')
 OR (question_type IN ('true_false','short_answer') AND (options IS NULL OR options = 'null'::jsonb)));

CREATE FUNCTION check_study_integrity() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE valid boolean;
BEGIN
 IF TG_TABLE_NAME = 'message_knowledge_points' THEN
   SELECT EXISTS(SELECT 1 FROM messages m JOIN conversations c ON c.id=m.conversation_id
      JOIN knowledge_points k ON k.course_id=c.course_id
      WHERE m.id=NEW.message_id AND k.id=NEW.knowledge_point_id) INTO valid;
 ELSIF TG_TABLE_NAME = 'question_knowledge_points' THEN
   SELECT EXISTS(SELECT 1 FROM questions q JOIN question_banks b ON b.id=q.bank_id
      JOIN knowledge_points k ON k.course_id=b.course_id
      WHERE q.id=NEW.question_id AND k.id=NEW.knowledge_point_id) INTO valid;
 ELSIF TG_TABLE_NAME = 'answer_attempts' THEN
   SELECT EXISTS(SELECT 1 FROM questions q JOIN question_banks b ON b.id=q.bank_id
      WHERE q.id=NEW.question_id AND b.user_id=NEW.user_id) INTO valid;
 ELSIF TG_TABLE_NAME = 'message_references' THEN
   SELECT EXISTS(SELECT 1 FROM messages a JOIN conversations ac ON ac.id=a.conversation_id
      JOIN messages s ON s.id=NEW.source_message_id JOIN conversations sc ON sc.id=s.conversation_id
      WHERE a.id=NEW.answer_message_id AND a.role='assistant' AND s.status='success'
      AND ac.user_id=sc.user_id AND ac.course_id=sc.course_id) INTO valid;
 ELSIF TG_TABLE_NAME = 'messages' THEN
   IF NEW.reply_to_id IS NULL THEN RETURN NEW; END IF;
   SELECT EXISTS(SELECT 1 FROM messages m WHERE m.id=NEW.reply_to_id AND m.role='user'
      AND m.conversation_id=NEW.conversation_id) INTO valid;
 END IF;
 IF NOT valid THEN
   RAISE EXCEPTION 'Cross-table ownership or course constraint violated on %', TG_TABLE_NAME USING ERRCODE='23514';
 END IF;
 RETURN NEW;
END;
$$;
CREATE TRIGGER trg_message_kp BEFORE INSERT OR UPDATE ON message_knowledge_points FOR EACH ROW EXECUTE FUNCTION check_study_integrity();
CREATE TRIGGER trg_question_kp BEFORE INSERT OR UPDATE ON question_knowledge_points FOR EACH ROW EXECUTE FUNCTION check_study_integrity();
CREATE TRIGGER trg_attempt_owner BEFORE INSERT OR UPDATE ON answer_attempts FOR EACH ROW EXECUTE FUNCTION check_study_integrity();
CREATE TRIGGER trg_reference_owner BEFORE INSERT OR UPDATE ON message_references FOR EACH ROW EXECUTE FUNCTION check_study_integrity();
CREATE TRIGGER trg_message_reply BEFORE INSERT OR UPDATE ON messages FOR EACH ROW EXECUTE FUNCTION check_study_integrity();
"""

def upgrade():
    op.execute(INTEGRITY_SQL)

def downgrade():
    for table, trigger in [('message_knowledge_points','trg_message_kp'),('question_knowledge_points','trg_question_kp'),
                           ('answer_attempts','trg_attempt_owner'),('message_references','trg_reference_owner'),('messages','trg_message_reply')]:
        op.execute('DROP TRIGGER '+trigger+' ON '+table)
    op.execute('DROP FUNCTION check_study_integrity()')
    for table, constraint in [('messages','ck_message_reply_role'),('messages','ck_message_nonempty'),('questions','ck_stem_nonempty'),('questions','ck_options_shape')]:
        op.execute('ALTER TABLE '+table+' DROP CONSTRAINT '+constraint)
