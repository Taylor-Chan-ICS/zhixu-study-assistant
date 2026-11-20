"""B: frozen initial eleven-table schema."""
from alembic import op

revision = '001'
down_revision = None
branch_labels = None
depends_on = None

SCHEMA_SQL = r"""
CREATE TABLE courses (
	id SERIAL NOT NULL, 
	name VARCHAR(160) NOT NULL, 
	description TEXT NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE users (
	id SERIAL NOT NULL, 
	login_name VARCHAR(64) NOT NULL, 
	password_hash TEXT NOT NULL, 
	answer_style VARCHAR(16) NOT NULL, 
	PRIMARY KEY (id), 
	CHECK (answer_style IN ('basic','concise')), 
	UNIQUE (login_name)
);

CREATE TABLE conversations (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	course_id INTEGER NOT NULL, 
	title VARCHAR(160) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE RESTRICT, 
	FOREIGN KEY(course_id) REFERENCES courses (id) ON DELETE RESTRICT
);

CREATE TABLE knowledge_points (
	id SERIAL NOT NULL, 
	course_id INTEGER NOT NULL, 
	name VARCHAR(100) NOT NULL, 
	chapter VARCHAR(100) NOT NULL, 
	aliases JSONB NOT NULL, 
	description TEXT NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (course_id, name), 
	FOREIGN KEY(course_id) REFERENCES courses (id) ON DELETE RESTRICT
);

CREATE TABLE question_banks (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	course_id INTEGER NOT NULL, 
	name VARCHAR(160) NOT NULL, 
	source_filename VARCHAR(255) NOT NULL, 
	import_request_id VARCHAR(80), 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (user_id, import_request_id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE RESTRICT, 
	FOREIGN KEY(course_id) REFERENCES courses (id) ON DELETE RESTRICT
);

CREATE TABLE messages (
	id SERIAL NOT NULL, 
	conversation_id INTEGER NOT NULL, 
	role VARCHAR(16) NOT NULL, 
	content TEXT NOT NULL, 
	status VARCHAR(16) NOT NULL, 
	reply_to_id INTEGER, 
	request_id VARCHAR(80), 
	generation_token VARCHAR(64), 
	error TEXT, 
	mode VARCHAR(16), 
	tool_trace JSONB, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (conversation_id, request_id), 
	UNIQUE (reply_to_id), 
	CHECK (role IN ('user','assistant')), 
	CHECK (status IN ('pending','success','failed')), 
	FOREIGN KEY(conversation_id) REFERENCES conversations (id) ON DELETE CASCADE, 
	FOREIGN KEY(reply_to_id) REFERENCES messages (id) ON DELETE CASCADE
);

CREATE TABLE questions (
	id SERIAL NOT NULL, 
	bank_id INTEGER NOT NULL, 
	question_type VARCHAR(24) NOT NULL, 
	stem TEXT NOT NULL, 
	options JSONB, 
	answer TEXT, 
	explanation TEXT, 
	PRIMARY KEY (id), 
	CHECK (question_type IN ('single_choice','multiple_choice','true_false','short_answer')), 
	FOREIGN KEY(bank_id) REFERENCES question_banks (id) ON DELETE CASCADE
);

CREATE TABLE answer_attempts (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	question_id INTEGER NOT NULL, 
	submitted_answer TEXT NOT NULL, 
	is_correct BOOLEAN, 
	request_id VARCHAR(80) NOT NULL, 
	answered_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (user_id, request_id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE RESTRICT, 
	FOREIGN KEY(question_id) REFERENCES questions (id) ON DELETE RESTRICT
);

CREATE TABLE message_knowledge_points (
	message_id INTEGER NOT NULL, 
	knowledge_point_id INTEGER NOT NULL, 
	source VARCHAR(16) NOT NULL, 
	PRIMARY KEY (message_id, knowledge_point_id), 
	CHECK (source IN ('ai','manual')), 
	FOREIGN KEY(message_id) REFERENCES messages (id) ON DELETE CASCADE, 
	FOREIGN KEY(knowledge_point_id) REFERENCES knowledge_points (id) ON DELETE RESTRICT
);

CREATE TABLE message_references (
	answer_message_id INTEGER NOT NULL, 
	source_message_id INTEGER NOT NULL, 
	PRIMARY KEY (answer_message_id, source_message_id), 
	CHECK (answer_message_id <> source_message_id), 
	FOREIGN KEY(answer_message_id) REFERENCES messages (id) ON DELETE CASCADE, 
	FOREIGN KEY(source_message_id) REFERENCES messages (id) ON DELETE CASCADE
);

CREATE TABLE question_knowledge_points (
	question_id INTEGER NOT NULL, 
	knowledge_point_id INTEGER NOT NULL, 
	source VARCHAR(16) NOT NULL, 
	PRIMARY KEY (question_id, knowledge_point_id), 
	CHECK (source IN ('upload','manual')), 
	FOREIGN KEY(question_id) REFERENCES questions (id) ON DELETE CASCADE, 
	FOREIGN KEY(knowledge_point_id) REFERENCES knowledge_points (id) ON DELETE RESTRICT
);
CREATE INDEX ix_conversation_owner ON conversations (user_id, course_id);
CREATE INDEX ix_bank_owner ON question_banks (user_id, course_id);
CREATE INDEX ix_message_time ON messages (conversation_id, created_at, id);
CREATE INDEX ix_question_type ON questions (bank_id, question_type);
CREATE INDEX ix_attempt_history ON answer_attempts (user_id, question_id, answered_at);
CREATE INDEX ix_message_kp ON message_knowledge_points (knowledge_point_id, message_id);
CREATE INDEX ix_question_kp ON question_knowledge_points (knowledge_point_id, question_id);
"""

def upgrade():
    op.execute(SCHEMA_SQL)

def downgrade():
    op.drop_table('question_knowledge_points')
    op.drop_table('message_references')
    op.drop_table('message_knowledge_points')
    op.drop_table('answer_attempts')
    op.drop_table('questions')
    op.drop_table('messages')
    op.drop_table('question_banks')
    op.drop_table('knowledge_points')
    op.drop_table('conversations')
    op.drop_table('users')
    op.drop_table('courses')
