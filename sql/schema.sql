-- PostgreSQL schema for Alembic revision 029_assessment_topics.
-- Initialize an empty database with Alembic, or import this file and then run
-- alembic stamp 029_assessment_topics. See README.md.

--
-- PostgreSQL database dump
--

\restrict CHUdJiTjQONpAmXnHYarxWSxfLo0oxl8zCBdPJGvgI8ClKCd0AlVXdDcLg4cHEv

-- Dumped from database version 17.7
-- Dumped by pg_dump version 17.7

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET transaction_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Name: check_knowledge_evidence_scope(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.check_knowledge_evidence_scope() RETURNS trigger
    LANGUAGE plpgsql
    SET search_path TO 'public', 'pg_temp'
    AS $$
        DECLARE cid integer;
        BEGIN
          IF TG_TABLE_NAME = 'knowledge_evidence_sources' THEN
            SELECT course_id INTO cid FROM study_tasks WHERE id=NEW.task_id;
            IF (NEW.chunk_id IS NOT NULL AND NOT EXISTS(
                    SELECT 1 FROM material_chunks c JOIN materials m ON m.id=c.material_id
                    WHERE c.id=NEW.chunk_id AND m.course_id=cid))
                OR (NEW.message_id IS NOT NULL AND NOT EXISTS(
                    SELECT 1 FROM messages m JOIN conversations c ON c.id=m.conversation_id
                    WHERE m.id=NEW.message_id AND c.course_id=cid))
                OR (TG_OP='UPDATE' AND EXISTS(
                    SELECT 1 FROM knowledge_evidence e JOIN knowledge_points p ON p.id=e.knowledge_point_id
                    WHERE e.source_id=NEW.id AND p.course_id<>cid)) THEN
                RAISE EXCEPTION 'Evidence source course mismatch' USING ERRCODE='23514';
            END IF;
          ELSIF NOT EXISTS (
            SELECT 1 FROM knowledge_evidence_sources s JOIN study_tasks t ON t.id=s.task_id
            JOIN knowledge_points p ON p.course_id=t.course_id
            WHERE s.id=NEW.source_id AND p.id=NEW.knowledge_point_id
          ) THEN
            RAISE EXCEPTION 'Evidence source course mismatch' USING ERRCODE='23514';
          END IF;
          RETURN NEW;
        END $$;


--
-- Name: check_question_bank_import_owner(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.check_question_bank_import_owner() RETURNS trigger
    LANGUAGE plpgsql
    SET search_path TO 'public', 'pg_temp'
    AS $$
        BEGIN
          IF NOT EXISTS (
              SELECT 1 FROM question_banks b JOIN courses c ON c.id=b.course_id
              WHERE b.id=NEW.bank_id AND c.user_id=NEW.user_id
          ) THEN
            RAISE EXCEPTION 'Question bank import owner mismatch' USING ERRCODE='23514';
          END IF;
          RETURN NEW;
        END;
        $$;


--
-- Name: check_required_task_material(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.check_required_task_material() RETURNS trigger
    LANGUAGE plpgsql
    SET search_path TO 'public', 'pg_temp'
    AS $$
    DECLARE affected_task_id integer;
    BEGIN
        IF TG_TABLE_NAME = 'study_tasks' THEN
            affected_task_id := NEW.id;
        ELSE
            affected_task_id := OLD.task_id;
        END IF;
        IF EXISTS (SELECT 1 FROM study_tasks t WHERE t.id = affected_task_id AND kind IN ('classify','book_outline','book_notes')
                   AND NOT EXISTS (SELECT 1 FROM study_task_materials s WHERE s.task_id = t.id)) THEN
            RAISE EXCEPTION 'Task requires a material' USING ERRCODE = '23514';
        END IF;
        RETURN NULL;
    END $$;


--
-- Name: check_study_integrity(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.check_study_integrity() RETURNS trigger
    LANGUAGE plpgsql
    SET search_path TO 'public', 'pg_temp'
    AS $$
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
               JOIN courses c ON c.id=b.course_id WHERE q.id=NEW.question_id AND c.user_id=NEW.user_id) INTO valid;
          ELSIF TG_TABLE_NAME = 'message_references' THEN
            SELECT EXISTS(SELECT 1 FROM messages a JOIN conversations ac ON ac.id=a.conversation_id
               JOIN messages s ON s.id=NEW.source_message_id JOIN conversations sc ON sc.id=s.conversation_id
               WHERE a.id=NEW.answer_message_id AND a.role='assistant' AND s.status='success'
               AND ac.course_id=sc.course_id ) INTO valid;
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


--
-- Name: check_study_scope(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.check_study_scope() RETURNS trigger
    LANGUAGE plpgsql
    SET search_path TO 'public', 'pg_temp'
    AS $$
    DECLARE cid INTEGER;
    BEGIN
      IF TG_TABLE_NAME='study_tasks' THEN
        IF NEW.material_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM materials WHERE id=NEW.material_id AND course_id=NEW.course_id) THEN
          RAISE EXCEPTION 'Material/task course mismatch' USING ERRCODE='23514';
        END IF;
      ELSIF TG_TABLE_NAME='knowledge_evidence' THEN
        SELECT course_id INTO cid FROM study_tasks WHERE id=NEW.task_id;
        IF NOT EXISTS(SELECT 1 FROM knowledge_points WHERE id=NEW.knowledge_point_id AND course_id=cid)
          OR (NEW.chunk_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM material_chunks c JOIN materials m ON m.id=c.material_id WHERE c.id=NEW.chunk_id AND m.course_id=cid))
          OR (NEW.message_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM messages m JOIN conversations c ON c.id=m.conversation_id WHERE m.id=NEW.message_id AND c.course_id=cid)) THEN
          RAISE EXCEPTION 'Evidence source course mismatch' USING ERRCODE='23514';
        END IF;
      ELSIF TG_TABLE_NAME='assessment_questions' THEN
        IF NOT EXISTS(SELECT 1 FROM study_tasks WHERE id=NEW.task_id AND kind='quiz') THEN
          RAISE EXCEPTION 'Assessment requires quiz task' USING ERRCODE='23514';
        END IF;
      ELSIF TG_TABLE_NAME='courses' THEN
        IF OLD.user_id<>NEW.user_id THEN
          RAISE EXCEPTION 'Course ownership is immutable' USING ERRCODE='23514';
        END IF;
      END IF;
      RETURN NEW;
    END; $$;


--
-- Name: check_task_material_scope(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.check_task_material_scope() RETURNS trigger
    LANGUAGE plpgsql
    SET search_path TO 'public', 'pg_temp'
    AS $$
    DECLARE former_task_id integer;
    BEGIN
        IF TG_TABLE_NAME = 'study_tasks' THEN
            IF EXISTS (SELECT 1 FROM study_task_materials s JOIN materials m ON m.id = s.material_id
                       WHERE s.task_id = NEW.id AND m.course_id <> NEW.course_id) THEN
                RAISE EXCEPTION 'Material/task course mismatch' USING ERRCODE = '23514';
            END IF;
        ELSE
            -- Serialize source changes with task updates, including the required-kind check.
            IF TG_OP = 'DELETE' THEN
                PERFORM 1 FROM study_tasks WHERE id = OLD.task_id FOR NO KEY UPDATE;
                RETURN OLD;
            END IF;
            IF TG_OP = 'UPDATE' THEN
                former_task_id := OLD.task_id;
            END IF;
            PERFORM 1 FROM study_tasks WHERE id IN (NEW.task_id, former_task_id) ORDER BY id FOR NO KEY UPDATE;
            IF NOT EXISTS (SELECT 1 FROM study_tasks t JOIN materials m ON m.id = NEW.material_id
                           WHERE t.id = NEW.task_id AND m.course_id = t.course_id) THEN
                RAISE EXCEPTION 'Material/task course mismatch' USING ERRCODE = '23514';
            END IF;
        END IF;
        RETURN NEW;
    END $$;


--
-- Name: normalize_assessment_question_type(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.normalize_assessment_question_type() RETURNS trigger
    LANGUAGE plpgsql
    SET search_path TO 'public', 'pg_temp'
    AS $$
        DECLARE fixed_type text;
        BEGIN
            SELECT parameters->>'question_type' INTO fixed_type
            FROM study_tasks WHERE id = NEW.task_id FOR NO KEY UPDATE;
            IF NEW.question_type = fixed_type THEN
                NEW.question_type := NULL;
            END IF;
            IF NEW.question_type IS NULL AND (
                fixed_type IS NULL OR fixed_type NOT IN (
                    'single_choice', 'multiple_choice', 'true_false',
                    'short_answer', 'extended_answer', 'code'
                )
            ) THEN
                RAISE check_violation USING MESSAGE = 'Assessment question requires a question type';
            END IF;
            RETURN NEW;
        END; $$;


--
-- Name: preserve_assessment_task_question_type(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.preserve_assessment_task_question_type() RETURNS trigger
    LANGUAGE plpgsql
    SET search_path TO 'public', 'pg_temp'
    AS $$
        BEGIN
            IF (OLD.parameters->>'question_type') IS DISTINCT FROM (NEW.parameters->>'question_type')
                AND EXISTS (SELECT 1 FROM assessment_questions
                            WHERE task_id = OLD.id AND question_type IS NULL)
            THEN
                RAISE check_violation USING MESSAGE = 'Assessment task type is used by saved questions';
            END IF;
            RETURN NEW;
        END; $$;


--
-- Name: retain_course_owner(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.retain_course_owner() RETURNS trigger
    LANGUAGE plpgsql
    SET search_path TO 'public', 'pg_temp'
    AS $$
        BEGIN
          IF NEW.course_id <> OLD.course_id AND NOT EXISTS (
              SELECT 1 FROM courses original JOIN courses target ON target.user_id=original.user_id
              WHERE original.id=OLD.course_id AND target.id=NEW.course_id
          ) THEN
            RAISE EXCEPTION 'Course owner mismatch' USING ERRCODE='23514';
          END IF;
          RETURN NEW;
        END;
        $$;


SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: answer_attempts; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.answer_attempts (
    id integer NOT NULL,
    user_id integer NOT NULL,
    question_id integer NOT NULL,
    submitted_answer text NOT NULL,
    is_correct boolean,
    request_id character varying(80) NOT NULL,
    answered_at timestamp with time zone NOT NULL,
    grading jsonb,
    CONSTRAINT ck_answer_attempts_score_from_verdict CHECK (((NOT (grading @> jsonb_build_object('score_from_verdict', true))) OR ((is_correct IS NOT NULL) AND (NOT (grading ? 'score'::text)))))
);


--
-- Name: answer_attempts_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.answer_attempts_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: answer_attempts_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.answer_attempts_id_seq OWNED BY public.answer_attempts.id;


--
-- Name: assessment_attempts; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.assessment_attempts (
    id integer NOT NULL,
    question_id integer NOT NULL,
    submitted_answer text NOT NULL,
    is_correct boolean,
    request_id character varying(80) NOT NULL,
    answered_at timestamp with time zone NOT NULL,
    grading jsonb,
    CONSTRAINT ck_assessment_attempts_score_from_verdict CHECK (((NOT (grading @> jsonb_build_object('score_from_verdict', true))) OR ((is_correct IS NOT NULL) AND (NOT (grading ? 'score'::text)))))
);


--
-- Name: assessment_attempts_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.assessment_attempts_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: assessment_attempts_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.assessment_attempts_id_seq OWNED BY public.assessment_attempts.id;


--
-- Name: assessment_questions; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.assessment_questions (
    practice_draft jsonb,
    draft_file bytea,
    id integer NOT NULL,
    task_id integer NOT NULL,
    "position" integer NOT NULL,
    question_type character varying(24),
    stem text NOT NULL,
    options jsonb,
    answer text NOT NULL,
    explanation text NOT NULL,
    sources jsonb NOT NULL,
    CONSTRAINT ck_assessment_questions_question_type CHECK (((question_type)::text = ANY ((ARRAY['single_choice'::character varying, 'multiple_choice'::character varying, 'true_false'::character varying, 'short_answer'::character varying, 'extended_answer'::character varying, 'code'::character varying])::text[])))
);


--
-- Name: assessment_questions_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.assessment_questions_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: assessment_questions_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.assessment_questions_id_seq OWNED BY public.assessment_questions.id;


--
-- Name: chat_attachments; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.chat_attachments (
    id integer NOT NULL,
    staged_conversation_id integer,
    message_id integer,
    filename character varying(255) NOT NULL,
    storage_key character varying(80) NOT NULL,
    checksum character varying(64) NOT NULL,
    size integer NOT NULL,
    created_at timestamp with time zone NOT NULL,
    CONSTRAINT ck_chat_attachment_owner CHECK (((staged_conversation_id IS NULL) <> (message_id IS NULL))),
    CONSTRAINT ck_chat_attachment_size CHECK ((size > 0))
);


--
-- Name: chat_attachments_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.chat_attachments_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: chat_attachments_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.chat_attachments_id_seq OWNED BY public.chat_attachments.id;


--
-- Name: conversations; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.conversations (
    id integer NOT NULL,
    course_id integer NOT NULL,
    title character varying(160) NOT NULL,
    created_at timestamp with time zone NOT NULL
);


--
-- Name: conversations_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.conversations_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: conversations_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.conversations_id_seq OWNED BY public.conversations.id;


--
-- Name: courses; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.courses (
    id integer NOT NULL,
    name character varying(160) NOT NULL,
    description text NOT NULL,
    user_id integer NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_course_name CHECK ((length(TRIM(BOTH FROM name)) > 0))
);


--
-- Name: courses_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.courses_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: courses_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.courses_id_seq OWNED BY public.courses.id;


--
-- Name: growth_course_plans; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.growth_course_plans (
    course_id integer NOT NULL,
    day date NOT NULL,
    generated_at timestamp with time zone NOT NULL,
    mode character varying(16) NOT NULL,
    items jsonb NOT NULL
);


--
-- Name: growth_intervals; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.growth_intervals (
    id integer NOT NULL,
    course_id integer,
    legacy_user_id integer,
    started_at timestamp with time zone NOT NULL,
    ended_at timestamp with time zone NOT NULL,
    CONSTRAINT ck_growth_interval_order CHECK ((ended_at > started_at)),
    CONSTRAINT ck_growth_interval_owner CHECK (((legacy_user_id IS NULL) <> (course_id IS NULL)))
);


--
-- Name: growth_intervals_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.growth_intervals_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: growth_intervals_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.growth_intervals_id_seq OWNED BY public.growth_intervals.id;


--
-- Name: growth_plans; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.growth_plans (
    user_id integer NOT NULL,
    day date NOT NULL,
    generated_at timestamp with time zone NOT NULL,
    mode character varying(16) NOT NULL,
    items jsonb NOT NULL
);


--
-- Name: growth_todos; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.growth_todos (
    id integer NOT NULL,
    user_id integer NOT NULL,
    day date NOT NULL,
    title character varying(140) NOT NULL,
    done boolean NOT NULL,
    request_id character varying(80) NOT NULL
);


--
-- Name: growth_todos_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.growth_todos_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: growth_todos_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.growth_todos_id_seq OWNED BY public.growth_todos.id;


--
-- Name: knowledge_evidence; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.knowledge_evidence (
    id integer NOT NULL,
    knowledge_point_id integer NOT NULL,
    keywords jsonb NOT NULL,
    source_id integer NOT NULL
);


--
-- Name: knowledge_evidence_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.knowledge_evidence_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: knowledge_evidence_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.knowledge_evidence_id_seq OWNED BY public.knowledge_evidence.id;


--
-- Name: knowledge_evidence_sources; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.knowledge_evidence_sources (
    id integer NOT NULL,
    task_id integer NOT NULL,
    message_id integer,
    chunk_id integer,
    source_snapshot text NOT NULL
);


--
-- Name: knowledge_evidence_sources_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.knowledge_evidence_sources_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: knowledge_evidence_sources_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.knowledge_evidence_sources_id_seq OWNED BY public.knowledge_evidence_sources.id;


--
-- Name: knowledge_points; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.knowledge_points (
    id integer NOT NULL,
    course_id integer NOT NULL,
    name character varying(100) NOT NULL,
    local_chapter character varying(100),
    local_aliases jsonb,
    local_description text,
    catalog_number integer,
    manually_edited boolean DEFAULT false NOT NULL,
    textbook_generated boolean DEFAULT false NOT NULL,
    preset_content_id character varying(64),
    CONSTRAINT ck_knowledge_point_content CHECK ((((catalog_number IS NULL) AND (preset_content_id IS NULL) AND (local_chapter IS NOT NULL) AND (local_aliases IS NOT NULL) AND (local_description IS NOT NULL)) OR ((catalog_number IS NOT NULL) AND (preset_content_id IS NOT NULL) AND (local_chapter IS NULL) AND (local_aliases IS NULL) AND (local_description IS NULL))))
);


--
-- Name: knowledge_points_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.knowledge_points_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: knowledge_points_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.knowledge_points_id_seq OWNED BY public.knowledge_points.id;


--
-- Name: material_chunks; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.material_chunks (
    id integer NOT NULL,
    material_id integer NOT NULL,
    "position" integer NOT NULL,
    location character varying(120) NOT NULL,
    content text NOT NULL
);


--
-- Name: material_chunks_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.material_chunks_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: material_chunks_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.material_chunks_id_seq OWNED BY public.material_chunks.id;


--
-- Name: materials; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.materials (
    id integer NOT NULL,
    course_id integer NOT NULL,
    filename character varying(255) NOT NULL,
    storage_key character varying(80) NOT NULL,
    checksum character varying(64) NOT NULL,
    size integer NOT NULL,
    created_at timestamp with time zone NOT NULL,
    display_name character varying(255),
    category character varying(16),
    category_source character varying(16) DEFAULT 'rule'::character varying NOT NULL,
    classification_request_id character varying(80),
    CONSTRAINT materials_category_check CHECK (((category)::text = ANY ((ARRAY['slides'::character varying, 'classwork'::character varying, 'lab'::character varying, 'textbook'::character varying, 'other'::character varying])::text[]))),
    CONSTRAINT materials_category_source_check CHECK ((((category_source)::text = ANY ((ARRAY['rule'::character varying, 'ai'::character varying, 'manual'::character varying])::text[])) AND (((category_source)::text = 'rule'::text) OR (category IS NOT NULL))))
);


--
-- Name: materials_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.materials_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: materials_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.materials_id_seq OWNED BY public.materials.id;


--
-- Name: message_knowledge_points; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.message_knowledge_points (
    message_id integer NOT NULL,
    knowledge_point_id integer NOT NULL,
    source character varying(16) NOT NULL,
    CONSTRAINT message_knowledge_points_source_check CHECK (((source)::text = ANY (ARRAY[('ai'::character varying)::text, ('manual'::character varying)::text])))
);


--
-- Name: message_references; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.message_references (
    answer_message_id integer NOT NULL,
    source_message_id integer NOT NULL,
    CONSTRAINT message_references_check CHECK ((answer_message_id <> source_message_id))
);


--
-- Name: messages; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.messages (
    id integer NOT NULL,
    conversation_id integer NOT NULL,
    role character varying(16) NOT NULL,
    content text NOT NULL,
    status character varying(16) NOT NULL,
    reply_to_id integer,
    request_id character varying(80),
    generation_token character varying(64),
    error text,
    mode character varying(16),
    tool_trace jsonb,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    CONSTRAINT ck_message_nonempty CHECK ((length(TRIM(BOTH FROM content)) > 0)),
    CONSTRAINT ck_message_reply_role CHECK (((((role)::text = 'user'::text) AND (reply_to_id IS NULL)) OR (((role)::text = 'assistant'::text) AND (reply_to_id IS NOT NULL)))),
    CONSTRAINT messages_role_check CHECK (((role)::text = ANY (ARRAY[('user'::character varying)::text, ('assistant'::character varying)::text]))),
    CONSTRAINT messages_status_check CHECK (((status)::text = ANY (ARRAY[('pending'::character varying)::text, ('success'::character varying)::text, ('failed'::character varying)::text])))
);


--
-- Name: messages_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.messages_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: messages_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.messages_id_seq OWNED BY public.messages.id;


--
-- Name: preset_knowledge_contents; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.preset_knowledge_contents (
    id character varying(64) NOT NULL,
    chapter character varying(100) NOT NULL,
    aliases jsonb NOT NULL,
    description text NOT NULL
);


--
-- Name: question_bank_imports; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.question_bank_imports (
    user_id integer NOT NULL,
    request_id character varying(80) NOT NULL,
    bank_id integer NOT NULL
);


--
-- Name: question_banks; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.question_banks (
    id integer NOT NULL,
    course_id integer NOT NULL,
    name character varying(160) NOT NULL,
    source_filename character varying(255) NOT NULL,
    created_at timestamp with time zone NOT NULL
);


--
-- Name: question_banks_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.question_banks_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: question_banks_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.question_banks_id_seq OWNED BY public.question_banks.id;


--
-- Name: question_knowledge_points; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.question_knowledge_points (
    question_id integer NOT NULL,
    knowledge_point_id integer NOT NULL,
    source character varying(16) NOT NULL,
    CONSTRAINT question_knowledge_points_source_check CHECK (((source)::text = ANY (ARRAY[('upload'::character varying)::text, ('manual'::character varying)::text])))
);


--
-- Name: questions; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.questions (
    practice_draft jsonb,
    draft_file bytea,
    id integer NOT NULL,
    bank_id integer NOT NULL,
    question_type character varying(24) NOT NULL,
    stem text NOT NULL,
    options jsonb,
    answer text,
    explanation text,
    CONSTRAINT ck_options_shape CHECK (((((question_type)::text = ANY ((ARRAY['single_choice'::character varying, 'multiple_choice'::character varying])::text[])) AND (options IS NOT NULL) AND (jsonb_typeof(options) = 'object'::text)) OR (((question_type)::text = ANY ((ARRAY['true_false'::character varying, 'short_answer'::character varying, 'extended_answer'::character varying, 'code'::character varying])::text[])) AND ((options IS NULL) OR (options = 'null'::jsonb))))),
    CONSTRAINT ck_questions_question_type CHECK (((question_type)::text = ANY ((ARRAY['single_choice'::character varying, 'multiple_choice'::character varying, 'true_false'::character varying, 'short_answer'::character varying, 'extended_answer'::character varying, 'code'::character varying])::text[]))),
    CONSTRAINT ck_stem_nonempty CHECK ((length(TRIM(BOTH FROM stem)) > 0))
);


--
-- Name: questions_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.questions_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: questions_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.questions_id_seq OWNED BY public.questions.id;


--
-- Name: removed_builtin_materials; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.removed_builtin_materials (
    course_id integer NOT NULL,
    source_id text NOT NULL
);


--
-- Name: study_task_materials; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.study_task_materials (
    task_id integer NOT NULL,
    material_id integer NOT NULL
);


--
-- Name: study_tasks; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.study_tasks (
    id integer NOT NULL,
    course_id integer NOT NULL,
    kind character varying(16) NOT NULL,
    status character varying(16) NOT NULL,
    request_id character varying(80) NOT NULL,
    parameters jsonb NOT NULL,
    result jsonb NOT NULL,
    progress integer NOT NULL,
    token character varying(64),
    error text,
    mode character varying(16) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    CONSTRAINT study_tasks_kind_check CHECK (((kind)::text = ANY ((ARRAY['material'::character varying, 'memory'::character varying, 'quiz'::character varying, 'classify'::character varying, 'book_outline'::character varying, 'book_notes'::character varying])::text[]))),
    CONSTRAINT study_tasks_status_check CHECK (((status)::text = ANY (ARRAY[('pending'::character varying)::text, ('running'::character varying)::text, ('success'::character varying)::text, ('failed'::character varying)::text])))
);


--
-- Name: study_tasks_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.study_tasks_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: study_tasks_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.study_tasks_id_seq OWNED BY public.study_tasks.id;


--
-- Name: users; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.users (
    id integer NOT NULL,
    login_name character varying(64) NOT NULL,
    password_hash text NOT NULL,
    answer_style character varying(16) NOT NULL,
    ai_model character varying(128),
    CONSTRAINT ck_users_answer_style CHECK (((answer_style)::text = ANY ((ARRAY['basic'::character varying, 'concise'::character varying, 'detailed'::character varying, 'guided'::character varying, 'review'::character varying])::text[])))
);


--
-- Name: users_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.users_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: users_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.users_id_seq OWNED BY public.users.id;


--
-- Name: answer_attempts id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.answer_attempts ALTER COLUMN id SET DEFAULT nextval('public.answer_attempts_id_seq'::regclass);


--
-- Name: assessment_attempts id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.assessment_attempts ALTER COLUMN id SET DEFAULT nextval('public.assessment_attempts_id_seq'::regclass);


--
-- Name: assessment_questions id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.assessment_questions ALTER COLUMN id SET DEFAULT nextval('public.assessment_questions_id_seq'::regclass);


--
-- Name: chat_attachments id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.chat_attachments ALTER COLUMN id SET DEFAULT nextval('public.chat_attachments_id_seq'::regclass);


--
-- Name: conversations id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.conversations ALTER COLUMN id SET DEFAULT nextval('public.conversations_id_seq'::regclass);


--
-- Name: courses id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.courses ALTER COLUMN id SET DEFAULT nextval('public.courses_id_seq'::regclass);


--
-- Name: growth_intervals id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.growth_intervals ALTER COLUMN id SET DEFAULT nextval('public.growth_intervals_id_seq'::regclass);


--
-- Name: growth_todos id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.growth_todos ALTER COLUMN id SET DEFAULT nextval('public.growth_todos_id_seq'::regclass);


--
-- Name: knowledge_evidence id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.knowledge_evidence ALTER COLUMN id SET DEFAULT nextval('public.knowledge_evidence_id_seq'::regclass);


--
-- Name: knowledge_evidence_sources id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.knowledge_evidence_sources ALTER COLUMN id SET DEFAULT nextval('public.knowledge_evidence_sources_id_seq'::regclass);


--
-- Name: knowledge_points id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.knowledge_points ALTER COLUMN id SET DEFAULT nextval('public.knowledge_points_id_seq'::regclass);


--
-- Name: material_chunks id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.material_chunks ALTER COLUMN id SET DEFAULT nextval('public.material_chunks_id_seq'::regclass);


--
-- Name: materials id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.materials ALTER COLUMN id SET DEFAULT nextval('public.materials_id_seq'::regclass);


--
-- Name: messages id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.messages ALTER COLUMN id SET DEFAULT nextval('public.messages_id_seq'::regclass);


--
-- Name: question_banks id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.question_banks ALTER COLUMN id SET DEFAULT nextval('public.question_banks_id_seq'::regclass);


--
-- Name: questions id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.questions ALTER COLUMN id SET DEFAULT nextval('public.questions_id_seq'::regclass);


--
-- Name: study_tasks id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.study_tasks ALTER COLUMN id SET DEFAULT nextval('public.study_tasks_id_seq'::regclass);


--
-- Name: users id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.users ALTER COLUMN id SET DEFAULT nextval('public.users_id_seq'::regclass);


--
-- Name: answer_attempts answer_attempts_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.answer_attempts
    ADD CONSTRAINT answer_attempts_pkey PRIMARY KEY (id);


--
-- Name: answer_attempts answer_attempts_user_id_request_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.answer_attempts
    ADD CONSTRAINT answer_attempts_user_id_request_id_key UNIQUE (user_id, request_id);


--
-- Name: assessment_attempts assessment_attempts_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.assessment_attempts
    ADD CONSTRAINT assessment_attempts_pkey PRIMARY KEY (id);


--
-- Name: assessment_attempts assessment_attempts_question_id_request_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.assessment_attempts
    ADD CONSTRAINT assessment_attempts_question_id_request_id_key UNIQUE (question_id, request_id);


--
-- Name: assessment_questions assessment_questions_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.assessment_questions
    ADD CONSTRAINT assessment_questions_pkey PRIMARY KEY (id);


--
-- Name: assessment_questions assessment_questions_task_id_position_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.assessment_questions
    ADD CONSTRAINT assessment_questions_task_id_position_key UNIQUE (task_id, "position");


--
-- Name: chat_attachments chat_attachments_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.chat_attachments
    ADD CONSTRAINT chat_attachments_pkey PRIMARY KEY (id);


--
-- Name: conversations conversations_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.conversations
    ADD CONSTRAINT conversations_pkey PRIMARY KEY (id);


--
-- Name: courses courses_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.courses
    ADD CONSTRAINT courses_pkey PRIMARY KEY (id);


--
-- Name: growth_course_plans growth_course_plans_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.growth_course_plans
    ADD CONSTRAINT growth_course_plans_pkey PRIMARY KEY (course_id, day);


--
-- Name: growth_intervals growth_intervals_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.growth_intervals
    ADD CONSTRAINT growth_intervals_pkey PRIMARY KEY (id);


--
-- Name: growth_plans growth_plans_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.growth_plans
    ADD CONSTRAINT growth_plans_pkey PRIMARY KEY (user_id, day);


--
-- Name: growth_todos growth_todos_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.growth_todos
    ADD CONSTRAINT growth_todos_pkey PRIMARY KEY (id);


--
-- Name: knowledge_evidence knowledge_evidence_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.knowledge_evidence
    ADD CONSTRAINT knowledge_evidence_pkey PRIMARY KEY (id);


--
-- Name: knowledge_evidence_sources knowledge_evidence_sources_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.knowledge_evidence_sources
    ADD CONSTRAINT knowledge_evidence_sources_pkey PRIMARY KEY (id);


--
-- Name: knowledge_points knowledge_points_course_id_name_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.knowledge_points
    ADD CONSTRAINT knowledge_points_course_id_name_key UNIQUE (course_id, name);


--
-- Name: knowledge_points knowledge_points_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.knowledge_points
    ADD CONSTRAINT knowledge_points_pkey PRIMARY KEY (id);


--
-- Name: material_chunks material_chunks_material_id_position_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.material_chunks
    ADD CONSTRAINT material_chunks_material_id_position_key UNIQUE (material_id, "position");


--
-- Name: material_chunks material_chunks_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.material_chunks
    ADD CONSTRAINT material_chunks_pkey PRIMARY KEY (id);


--
-- Name: materials materials_course_id_checksum_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.materials
    ADD CONSTRAINT materials_course_id_checksum_key UNIQUE (course_id, checksum);


--
-- Name: materials materials_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.materials
    ADD CONSTRAINT materials_pkey PRIMARY KEY (id);


--
-- Name: materials materials_storage_key_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.materials
    ADD CONSTRAINT materials_storage_key_key UNIQUE (storage_key);


--
-- Name: message_knowledge_points message_knowledge_points_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.message_knowledge_points
    ADD CONSTRAINT message_knowledge_points_pkey PRIMARY KEY (message_id, knowledge_point_id);


--
-- Name: message_references message_references_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.message_references
    ADD CONSTRAINT message_references_pkey PRIMARY KEY (answer_message_id, source_message_id);


--
-- Name: messages messages_conversation_id_request_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.messages
    ADD CONSTRAINT messages_conversation_id_request_id_key UNIQUE (conversation_id, request_id);


--
-- Name: messages messages_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.messages
    ADD CONSTRAINT messages_pkey PRIMARY KEY (id);


--
-- Name: messages messages_reply_to_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.messages
    ADD CONSTRAINT messages_reply_to_id_key UNIQUE (reply_to_id);


--
-- Name: preset_knowledge_contents preset_knowledge_contents_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.preset_knowledge_contents
    ADD CONSTRAINT preset_knowledge_contents_pkey PRIMARY KEY (id);


--
-- Name: question_bank_imports question_bank_imports_bank_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.question_bank_imports
    ADD CONSTRAINT question_bank_imports_bank_id_key UNIQUE (bank_id);


--
-- Name: question_bank_imports question_bank_imports_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.question_bank_imports
    ADD CONSTRAINT question_bank_imports_pkey PRIMARY KEY (user_id, request_id);


--
-- Name: question_banks question_banks_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.question_banks
    ADD CONSTRAINT question_banks_pkey PRIMARY KEY (id);


--
-- Name: question_knowledge_points question_knowledge_points_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.question_knowledge_points
    ADD CONSTRAINT question_knowledge_points_pkey PRIMARY KEY (question_id, knowledge_point_id);


--
-- Name: questions questions_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.questions
    ADD CONSTRAINT questions_pkey PRIMARY KEY (id);


--
-- Name: removed_builtin_materials removed_builtin_materials_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.removed_builtin_materials
    ADD CONSTRAINT removed_builtin_materials_pkey PRIMARY KEY (course_id, source_id);


--
-- Name: study_task_materials study_task_materials_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.study_task_materials
    ADD CONSTRAINT study_task_materials_pkey PRIMARY KEY (task_id);


--
-- Name: study_tasks study_tasks_course_id_request_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.study_tasks
    ADD CONSTRAINT study_tasks_course_id_request_id_key UNIQUE (course_id, request_id);


--
-- Name: study_tasks study_tasks_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.study_tasks
    ADD CONSTRAINT study_tasks_pkey PRIMARY KEY (id);


--
-- Name: chat_attachments uq_chat_attachment_storage_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.chat_attachments
    ADD CONSTRAINT uq_chat_attachment_storage_key UNIQUE (storage_key);


--
-- Name: knowledge_points uq_course_catalog_number; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.knowledge_points
    ADD CONSTRAINT uq_course_catalog_number UNIQUE (course_id, catalog_number);


--
-- Name: growth_todos uq_growth_todo_request; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.growth_todos
    ADD CONSTRAINT uq_growth_todo_request UNIQUE (user_id, request_id);


--
-- Name: users users_login_name_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_login_name_key UNIQUE (login_name);


--
-- Name: users users_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_pkey PRIMARY KEY (id);


--
-- Name: ix_assessment_attempts_question_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_assessment_attempts_question_id ON public.assessment_attempts USING btree (question_id);


--
-- Name: ix_assessment_questions_task_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_assessment_questions_task_id ON public.assessment_questions USING btree (task_id);


--
-- Name: ix_attempt_history; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_attempt_history ON public.answer_attempts USING btree (user_id, question_id, answered_at);


--
-- Name: ix_chat_attachments_message_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_chat_attachments_message_id ON public.chat_attachments USING btree (message_id);


--
-- Name: ix_chat_attachments_staged_conversation_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_chat_attachments_staged_conversation_id ON public.chat_attachments USING btree (staged_conversation_id);


--
-- Name: ix_conversations_course_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_conversations_course_id ON public.conversations USING btree (course_id);


--
-- Name: ix_courses_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_courses_user_id ON public.courses USING btree (user_id);


--
-- Name: ix_growth_interval_course_end; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_growth_interval_course_end ON public.growth_intervals USING btree (course_id, ended_at);


--
-- Name: ix_growth_interval_legacy_user_end; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_growth_interval_legacy_user_end ON public.growth_intervals USING btree (legacy_user_id, ended_at);


--
-- Name: ix_growth_todo_day; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_growth_todo_day ON public.growth_todos USING btree (user_id, day);


--
-- Name: ix_knowledge_evidence_knowledge_point_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_knowledge_evidence_knowledge_point_id ON public.knowledge_evidence USING btree (knowledge_point_id);


--
-- Name: ix_knowledge_evidence_source_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_knowledge_evidence_source_id ON public.knowledge_evidence USING btree (source_id);


--
-- Name: ix_knowledge_evidence_sources_chunk_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_knowledge_evidence_sources_chunk_id ON public.knowledge_evidence_sources USING btree (chunk_id);


--
-- Name: ix_knowledge_evidence_sources_task_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_knowledge_evidence_sources_task_id ON public.knowledge_evidence_sources USING btree (task_id);


--
-- Name: ix_material_chunks_material_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_material_chunks_material_id ON public.material_chunks USING btree (material_id);


--
-- Name: ix_materials_course_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_materials_course_id ON public.materials USING btree (course_id);


--
-- Name: ix_message_kp; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_message_kp ON public.message_knowledge_points USING btree (knowledge_point_id, message_id);


--
-- Name: ix_message_time; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_message_time ON public.messages USING btree (conversation_id, created_at, id);


--
-- Name: ix_question_banks_course_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_question_banks_course_id ON public.question_banks USING btree (course_id);


--
-- Name: ix_question_kp; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_question_kp ON public.question_knowledge_points USING btree (knowledge_point_id, question_id);


--
-- Name: ix_question_type; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_question_type ON public.questions USING btree (bank_id, question_type);


--
-- Name: ix_study_task_materials_material_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_study_task_materials_material_id ON public.study_task_materials USING btree (material_id);


--
-- Name: ix_study_tasks_course_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_study_tasks_course_id ON public.study_tasks USING btree (course_id);


--
-- Name: ix_task_queue; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_task_queue ON public.study_tasks USING btree (status, created_at);


--
-- Name: assessment_questions trg_assessment_scope; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_assessment_scope BEFORE INSERT OR UPDATE ON public.assessment_questions FOR EACH ROW EXECUTE FUNCTION public.check_study_scope();


--
-- Name: answer_attempts trg_attempt_owner; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_attempt_owner BEFORE INSERT OR UPDATE ON public.answer_attempts FOR EACH ROW EXECUTE FUNCTION public.check_study_integrity();


--
-- Name: question_banks trg_bank_course; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_bank_course BEFORE UPDATE OF course_id ON public.question_banks FOR EACH ROW EXECUTE FUNCTION public.retain_course_owner();


--
-- Name: conversations trg_conversation_course; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_conversation_course BEFORE UPDATE OF course_id ON public.conversations FOR EACH ROW EXECUTE FUNCTION public.retain_course_owner();


--
-- Name: courses trg_course_immutable; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_course_immutable BEFORE UPDATE ON public.courses FOR EACH ROW EXECUTE FUNCTION public.check_study_scope();


--
-- Name: study_task_materials trg_keep_required_task_material; Type: TRIGGER; Schema: public; Owner: -
--

CREATE CONSTRAINT TRIGGER trg_keep_required_task_material AFTER DELETE OR UPDATE OF task_id ON public.study_task_materials DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION public.check_required_task_material();


--
-- Name: knowledge_evidence trg_knowledge_evidence_scope; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_knowledge_evidence_scope BEFORE INSERT OR UPDATE ON public.knowledge_evidence FOR EACH ROW EXECUTE FUNCTION public.check_knowledge_evidence_scope();


--
-- Name: knowledge_evidence_sources trg_knowledge_evidence_source_scope; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_knowledge_evidence_source_scope BEFORE INSERT OR UPDATE ON public.knowledge_evidence_sources FOR EACH ROW EXECUTE FUNCTION public.check_knowledge_evidence_scope();


--
-- Name: message_knowledge_points trg_message_kp; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_message_kp BEFORE INSERT OR UPDATE ON public.message_knowledge_points FOR EACH ROW EXECUTE FUNCTION public.check_study_integrity();


--
-- Name: messages trg_message_reply; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_message_reply BEFORE INSERT OR UPDATE ON public.messages FOR EACH ROW EXECUTE FUNCTION public.check_study_integrity();


--
-- Name: assessment_questions trg_normalize_assessment_question_type; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_normalize_assessment_question_type BEFORE INSERT OR UPDATE OF task_id, question_type ON public.assessment_questions FOR EACH ROW EXECUTE FUNCTION public.normalize_assessment_question_type();


--
-- Name: study_tasks trg_preserve_assessment_task_question_type; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_preserve_assessment_task_question_type BEFORE UPDATE OF parameters ON public.study_tasks FOR EACH ROW EXECUTE FUNCTION public.preserve_assessment_task_question_type();


--
-- Name: question_bank_imports trg_question_bank_import_owner; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_question_bank_import_owner BEFORE INSERT OR UPDATE ON public.question_bank_imports FOR EACH ROW EXECUTE FUNCTION public.check_question_bank_import_owner();


--
-- Name: question_knowledge_points trg_question_kp; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_question_kp BEFORE INSERT OR UPDATE ON public.question_knowledge_points FOR EACH ROW EXECUTE FUNCTION public.check_study_integrity();


--
-- Name: message_references trg_reference_owner; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_reference_owner BEFORE INSERT OR UPDATE ON public.message_references FOR EACH ROW EXECUTE FUNCTION public.check_study_integrity();


--
-- Name: study_tasks trg_required_task_material; Type: TRIGGER; Schema: public; Owner: -
--

CREATE CONSTRAINT TRIGGER trg_required_task_material AFTER INSERT OR UPDATE OF kind ON public.study_tasks DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION public.check_required_task_material();


--
-- Name: study_task_materials trg_task_material_scope; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_task_material_scope BEFORE INSERT OR DELETE OR UPDATE ON public.study_task_materials FOR EACH ROW EXECUTE FUNCTION public.check_task_material_scope();


--
-- Name: study_tasks trg_task_scope; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_task_scope BEFORE UPDATE ON public.study_tasks FOR EACH ROW EXECUTE FUNCTION public.check_task_material_scope();


--
-- Name: answer_attempts answer_attempts_question_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.answer_attempts
    ADD CONSTRAINT answer_attempts_question_id_fkey FOREIGN KEY (question_id) REFERENCES public.questions(id) ON DELETE RESTRICT;


--
-- Name: answer_attempts answer_attempts_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.answer_attempts
    ADD CONSTRAINT answer_attempts_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE RESTRICT;


--
-- Name: assessment_attempts assessment_attempts_question_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.assessment_attempts
    ADD CONSTRAINT assessment_attempts_question_id_fkey FOREIGN KEY (question_id) REFERENCES public.assessment_questions(id) ON DELETE RESTRICT;


--
-- Name: assessment_questions assessment_questions_task_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.assessment_questions
    ADD CONSTRAINT assessment_questions_task_id_fkey FOREIGN KEY (task_id) REFERENCES public.study_tasks(id) ON DELETE RESTRICT;


--
-- Name: chat_attachments chat_attachments_conversation_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.chat_attachments
    ADD CONSTRAINT chat_attachments_conversation_id_fkey FOREIGN KEY (staged_conversation_id) REFERENCES public.conversations(id) ON DELETE CASCADE;


--
-- Name: chat_attachments chat_attachments_message_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.chat_attachments
    ADD CONSTRAINT chat_attachments_message_id_fkey FOREIGN KEY (message_id) REFERENCES public.messages(id) ON DELETE CASCADE;


--
-- Name: conversations conversations_course_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.conversations
    ADD CONSTRAINT conversations_course_id_fkey FOREIGN KEY (course_id) REFERENCES public.courses(id) ON DELETE RESTRICT;


--
-- Name: courses fk_course_user; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.courses
    ADD CONSTRAINT fk_course_user FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE RESTRICT;


--
-- Name: knowledge_evidence fk_knowledge_evidence_source; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.knowledge_evidence
    ADD CONSTRAINT fk_knowledge_evidence_source FOREIGN KEY (source_id) REFERENCES public.knowledge_evidence_sources(id) ON DELETE CASCADE;


--
-- Name: knowledge_points fk_knowledge_point_preset_content; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.knowledge_points
    ADD CONSTRAINT fk_knowledge_point_preset_content FOREIGN KEY (preset_content_id) REFERENCES public.preset_knowledge_contents(id) ON DELETE RESTRICT;


--
-- Name: growth_course_plans growth_course_plans_course_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.growth_course_plans
    ADD CONSTRAINT growth_course_plans_course_id_fkey FOREIGN KEY (course_id) REFERENCES public.courses(id) ON DELETE CASCADE;


--
-- Name: growth_intervals growth_intervals_course_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.growth_intervals
    ADD CONSTRAINT growth_intervals_course_id_fkey FOREIGN KEY (course_id) REFERENCES public.courses(id) ON DELETE CASCADE;


--
-- Name: growth_intervals growth_intervals_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.growth_intervals
    ADD CONSTRAINT growth_intervals_user_id_fkey FOREIGN KEY (legacy_user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: growth_plans growth_plans_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.growth_plans
    ADD CONSTRAINT growth_plans_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: growth_todos growth_todos_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.growth_todos
    ADD CONSTRAINT growth_todos_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: knowledge_evidence knowledge_evidence_knowledge_point_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.knowledge_evidence
    ADD CONSTRAINT knowledge_evidence_knowledge_point_id_fkey FOREIGN KEY (knowledge_point_id) REFERENCES public.knowledge_points(id) ON DELETE RESTRICT;


--
-- Name: knowledge_evidence_sources knowledge_evidence_sources_chunk_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.knowledge_evidence_sources
    ADD CONSTRAINT knowledge_evidence_sources_chunk_id_fkey FOREIGN KEY (chunk_id) REFERENCES public.material_chunks(id) ON DELETE RESTRICT;


--
-- Name: knowledge_evidence_sources knowledge_evidence_sources_message_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.knowledge_evidence_sources
    ADD CONSTRAINT knowledge_evidence_sources_message_id_fkey FOREIGN KEY (message_id) REFERENCES public.messages(id) ON DELETE SET NULL;


--
-- Name: knowledge_evidence_sources knowledge_evidence_sources_task_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.knowledge_evidence_sources
    ADD CONSTRAINT knowledge_evidence_sources_task_id_fkey FOREIGN KEY (task_id) REFERENCES public.study_tasks(id) ON DELETE RESTRICT;


--
-- Name: knowledge_points knowledge_points_course_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.knowledge_points
    ADD CONSTRAINT knowledge_points_course_id_fkey FOREIGN KEY (course_id) REFERENCES public.courses(id) ON DELETE RESTRICT;


--
-- Name: material_chunks material_chunks_material_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.material_chunks
    ADD CONSTRAINT material_chunks_material_id_fkey FOREIGN KEY (material_id) REFERENCES public.materials(id) ON DELETE CASCADE;


--
-- Name: materials materials_course_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.materials
    ADD CONSTRAINT materials_course_id_fkey FOREIGN KEY (course_id) REFERENCES public.courses(id) ON DELETE RESTRICT;


--
-- Name: message_knowledge_points message_knowledge_points_knowledge_point_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.message_knowledge_points
    ADD CONSTRAINT message_knowledge_points_knowledge_point_id_fkey FOREIGN KEY (knowledge_point_id) REFERENCES public.knowledge_points(id) ON DELETE RESTRICT;


--
-- Name: message_knowledge_points message_knowledge_points_message_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.message_knowledge_points
    ADD CONSTRAINT message_knowledge_points_message_id_fkey FOREIGN KEY (message_id) REFERENCES public.messages(id) ON DELETE CASCADE;


--
-- Name: message_references message_references_answer_message_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.message_references
    ADD CONSTRAINT message_references_answer_message_id_fkey FOREIGN KEY (answer_message_id) REFERENCES public.messages(id) ON DELETE CASCADE;


--
-- Name: message_references message_references_source_message_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.message_references
    ADD CONSTRAINT message_references_source_message_id_fkey FOREIGN KEY (source_message_id) REFERENCES public.messages(id) ON DELETE CASCADE;


--
-- Name: messages messages_conversation_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.messages
    ADD CONSTRAINT messages_conversation_id_fkey FOREIGN KEY (conversation_id) REFERENCES public.conversations(id) ON DELETE CASCADE;


--
-- Name: messages messages_reply_to_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.messages
    ADD CONSTRAINT messages_reply_to_id_fkey FOREIGN KEY (reply_to_id) REFERENCES public.messages(id) ON DELETE CASCADE;


--
-- Name: question_bank_imports question_bank_imports_bank_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.question_bank_imports
    ADD CONSTRAINT question_bank_imports_bank_id_fkey FOREIGN KEY (bank_id) REFERENCES public.question_banks(id) ON DELETE CASCADE;


--
-- Name: question_bank_imports question_bank_imports_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.question_bank_imports
    ADD CONSTRAINT question_bank_imports_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE RESTRICT;


--
-- Name: question_banks question_banks_course_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.question_banks
    ADD CONSTRAINT question_banks_course_id_fkey FOREIGN KEY (course_id) REFERENCES public.courses(id) ON DELETE RESTRICT;


--
-- Name: question_knowledge_points question_knowledge_points_knowledge_point_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.question_knowledge_points
    ADD CONSTRAINT question_knowledge_points_knowledge_point_id_fkey FOREIGN KEY (knowledge_point_id) REFERENCES public.knowledge_points(id) ON DELETE RESTRICT;


--
-- Name: question_knowledge_points question_knowledge_points_question_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.question_knowledge_points
    ADD CONSTRAINT question_knowledge_points_question_id_fkey FOREIGN KEY (question_id) REFERENCES public.questions(id) ON DELETE CASCADE;


--
-- Name: questions questions_bank_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.questions
    ADD CONSTRAINT questions_bank_id_fkey FOREIGN KEY (bank_id) REFERENCES public.question_banks(id) ON DELETE CASCADE;


--
-- Name: removed_builtin_materials removed_builtin_materials_course_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.removed_builtin_materials
    ADD CONSTRAINT removed_builtin_materials_course_id_fkey FOREIGN KEY (course_id) REFERENCES public.courses(id) ON DELETE CASCADE;


--
-- Name: study_task_materials study_task_materials_material_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.study_task_materials
    ADD CONSTRAINT study_task_materials_material_id_fkey FOREIGN KEY (material_id) REFERENCES public.materials(id) ON DELETE RESTRICT;


--
-- Name: study_task_materials study_task_materials_task_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.study_task_materials
    ADD CONSTRAINT study_task_materials_task_id_fkey FOREIGN KEY (task_id) REFERENCES public.study_tasks(id) ON DELETE CASCADE;


--
-- Name: study_tasks study_tasks_course_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.study_tasks
    ADD CONSTRAINT study_tasks_course_id_fkey FOREIGN KEY (course_id) REFERENCES public.courses(id) ON DELETE RESTRICT;


--
-- Ordered generated question annotations

CREATE TABLE public.assessment_question_topics (
    question_id integer NOT NULL REFERENCES public.assessment_questions(id) ON DELETE CASCADE,
    position integer NOT NULL CONSTRAINT ck_assessment_topic_position CHECK (position > 0),
    label_snapshot text NOT NULL,
    knowledge_point_id integer REFERENCES public.knowledge_points(id) ON DELETE SET NULL,
    PRIMARY KEY (question_id, position)
);
CREATE INDEX ix_assessment_topic_point ON public.assessment_question_topics (knowledge_point_id, question_id);

CREATE FUNCTION public.assessment_topic_id(cid integer, label text) RETURNS integer
LANGUAGE sql STABLE SET search_path TO public, pg_temp AS $$
    SELECT coalesce(
        (SELECT id FROM knowledge_points WHERE course_id = cid AND name = label),
        (SELECT min(k.id) FROM knowledge_points k
         LEFT JOIN preset_knowledge_contents p ON p.id = k.preset_content_id
         WHERE k.course_id = cid AND jsonb_typeof(coalesce(k.local_aliases, p.aliases)) = 'array'
           AND coalesce(k.local_aliases, p.aliases) ? label
         HAVING count(*) = 1)
    );
$$;

CREATE FUNCTION public.check_assessment_topic() RETURNS trigger
LANGUAGE plpgsql SET search_path TO public, pg_temp AS $$
DECLARE cid integer;
BEGIN
    SELECT t.course_id INTO cid FROM assessment_questions q JOIN study_tasks t ON t.id=q.task_id
    WHERE q.id=NEW.question_id FOR SHARE OF q,t;
    IF NEW.knowledge_point_id IS NULL THEN
        IF TG_OP = 'INSERT' OR NEW.label_snapshot IS DISTINCT FROM OLD.label_snapshot THEN
            NEW.knowledge_point_id := assessment_topic_id(cid, NEW.label_snapshot);
        END IF;
    END IF;
    IF NEW.knowledge_point_id IS NOT NULL THEN
        PERFORM 1 FROM knowledge_points WHERE id=NEW.knowledge_point_id AND course_id=cid FOR SHARE;
        IF NOT FOUND THEN
            RAISE EXCEPTION 'Assessment topic belongs to another course' USING ERRCODE='23514';
        END IF;
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER trg_assessment_topic BEFORE INSERT OR UPDATE ON public.assessment_question_topics
FOR EACH ROW EXECUTE FUNCTION public.check_assessment_topic();

CREATE FUNCTION public.check_assessment_topic_parent() RETURNS trigger
LANGUAGE plpgsql SET search_path TO public, pg_temp AS $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM assessment_question_topics a JOIN knowledge_points p ON p.id=a.knowledge_point_id
        JOIN assessment_questions q ON q.id=a.question_id JOIN study_tasks t ON t.id=q.task_id
        WHERE p.course_id <> t.course_id AND
          ((TG_TABLE_NAME='study_tasks' AND t.id=NEW.id) OR
           (TG_TABLE_NAME='assessment_questions' AND q.id=NEW.id) OR
           (TG_TABLE_NAME='knowledge_points' AND p.id=NEW.id))
    ) THEN
        RAISE EXCEPTION 'Moving parent would cross assessment topic course boundaries' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER trg_assessment_topic_task AFTER UPDATE OF course_id ON public.study_tasks
FOR EACH ROW WHEN (OLD.course_id IS DISTINCT FROM NEW.course_id) EXECUTE FUNCTION public.check_assessment_topic_parent();
CREATE TRIGGER trg_assessment_topic_question AFTER UPDATE OF task_id ON public.assessment_questions
FOR EACH ROW WHEN (OLD.task_id IS DISTINCT FROM NEW.task_id) EXECUTE FUNCTION public.check_assessment_topic_parent();
CREATE TRIGGER trg_assessment_topic_point AFTER UPDATE OF course_id ON public.knowledge_points
FOR EACH ROW WHEN (OLD.course_id IS DISTINCT FROM NEW.course_id) EXECUTE FUNCTION public.check_assessment_topic_parent();

-- PostgreSQL database dump complete
--

\unrestrict CHUdJiTjQONpAmXnHYarxWSxfLo0oxl8zCBdPJGvgI8ClKCd0AlVXdDcLg4cHEv

