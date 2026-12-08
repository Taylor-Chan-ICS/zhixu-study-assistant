-- B: parameterized examples. :user_id always comes from authenticated identity.
-- 1. Ranked history: two fragments, one known alias, any selected knowledge point.
-- Bind each ILIKE pattern with surrounding %. Escape literal /, % and _ with /.
-- :alias_regex is an escaped English alias with word boundaries.
SELECT m.id, m.role, m.content, m.created_at
FROM messages m JOIN conversations c ON c.id=m.conversation_id
JOIN courses owner ON owner.id=c.course_id
WHERE owner.user_id=:user_id AND c.course_id=:course_id AND m.status='success'
  AND m.created_at>=:start_time AND m.created_at<=:end_time
  AND (m.content ILIKE :escaped_pattern1 ESCAPE '/' OR m.content ~* :alias_regex)
  AND m.content ILIKE :escaped_pattern2 ESCAPE '/'
  AND EXISTS (SELECT 1 FROM message_knowledge_points mk
              WHERE mk.message_id=m.id AND mk.knowledge_point_id IN (:kp1,:kp2))
ORDER BY (CASE WHEN m.content ILIKE :escaped_phrase ESCAPE '/' THEN 3 ELSE 0 END
        + CASE WHEN m.content ILIKE :escaped_pattern1 ESCAPE '/' THEN 1 ELSE 0 END
        + CASE WHEN m.content ILIKE :escaped_pattern2 ESCAPE '/' THEN 1 ELSE 0 END) DESC,
         m.created_at DESC, m.id DESC LIMIT :limit OFFSET :offset;

-- 2. Owned question list. Reference answers intentionally fetched separately.
SELECT q.id, q.question_type, q.stem, q.options
FROM questions q JOIN question_banks b ON b.id=q.bank_id
JOIN courses owner ON owner.id=b.course_id
WHERE owner.user_id=:user_id AND b.course_id=:course_id
  AND b.id=:bank_id AND q.question_type=:question_type
ORDER BY q.id LIMIT :limit OFFSET :offset;

-- 3. Find questions by knowledge point; EXISTS prevents duplicate rows.
SELECT q.id,q.stem FROM questions q JOIN question_banks b ON b.id=q.bank_id
JOIN courses owner ON owner.id=b.course_id
WHERE owner.user_id=:user_id AND b.course_id=:course_id
AND EXISTS (SELECT 1 FROM question_knowledge_points k
            WHERE k.question_id=q.id AND k.knowledge_point_id=:knowledge_point_id)
ORDER BY q.id;

-- 4. Practice review: NULL means ungraded, never a wrong answer.
SELECT a.id,a.submitted_answer,a.is_correct,a.answered_at
FROM answer_attempts a JOIN questions q ON q.id=a.question_id
JOIN question_banks b ON b.id=q.bank_id
JOIN courses owner ON owner.id=b.course_id
WHERE a.user_id=:user_id AND owner.user_id=:user_id AND q.id=:question_id
ORDER BY a.answered_at DESC,a.id DESC;

-- 5. Citation re-check.
SELECT m.id,m.content FROM messages m JOIN conversations c ON c.id=m.conversation_id
JOIN courses owner ON owner.id=c.course_id
WHERE m.id=:source_message_id AND owner.user_id=:user_id AND c.course_id=:course_id;

-- 6. Index inspection (replace parameter syntax in a SQL client).
-- EXPLAIN (ANALYZE, BUFFERS) SELECT id FROM question_banks WHERE course_id=1 ORDER BY created_at DESC, id DESC;
-- Tiny demo data may use sequential scans; this does not establish index uselessness.
