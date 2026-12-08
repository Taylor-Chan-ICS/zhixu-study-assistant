import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from fastapi import HTTPException
from sqlalchemy import select, or_, and_, case
from .models import Course, Message, Conversation, KnowledgePoint, MessageKnowledgePoint

TZ = ZoneInfo('Asia/Shanghai')
MAX_EXACT_ALIASES = 5
MAX_ALTERNATIVES = 16
EXCERPT_LENGTH = 200
CHINESE_COURSE_TERM = re.compile(r'[\u3400-\u9fff]{3,}')
CHINESE_SEARCH_FRAGMENT = re.compile(r'[\u3400-\u9fff]{2,}')

def last_week(clock=None):
    clock = (clock or datetime.now(TZ)).astimezone(TZ)
    end = clock.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=clock.weekday())
    return end - timedelta(days=7), end - timedelta(microseconds=1)

def valid_tags(db, course_id, ids):
    ids = set(ids)
    actual = set(db.scalars(select(KnowledgePoint.id).where(KnowledgePoint.course_id == course_id, KnowledgePoint.id.in_(ids))).all())
    if ids != actual:
        raise HTTPException(422, '含有无效或其他课程的知识点')
    return sorted(ids)

def match_tags(db, course_id, text):
    text = text.casefold()
    return [p.id for p in db.scalars(select(KnowledgePoint).where(KnowledgePoint.course_id == course_id)).all()
            if any(s.casefold() in text for s in [p.name] + p.aliases)]

def keyword_fragments(keyword, spellings):
    """Keep registered phrases together, while allowing independent terms around them."""
    if ' ' not in keyword:
        return [keyword]
    phrases = sorted((word for word, points in spellings.items() if ' ' in word and len(points) == 1),
                     key=lambda word: (-len(word), word))
    if not phrases:
        return keyword.split()
    registered = '|'.join(map(re.escape, phrases))
    return re.findall(r'(?<!\S)(?:' + registered + r')(?!\S)|\S+', keyword, flags=re.IGNORECASE)


def history_keyword_plan(db, course_id, keyword):
    """Resolve spellings through exact phrases and broader Chinese course terms."""
    if not keyword:
        return [], None
    spellings = {}
    vocabularies = []
    catalog = db.execute(select(KnowledgePoint.name, KnowledgePoint.aliases).where(KnowledgePoint.course_id == course_id))
    for name, aliases in catalog:
        vocabulary = {word.casefold(): word for value in [name, *aliases] if (word := ' '.join(value.split()))}
        vocabularies.append(vocabulary)
        for term in vocabulary:
            spellings.setdefault(term, []).append(vocabulary)
    terms = {}
    for word in keyword_fragments(keyword, spellings):
        terms.setdefault(word.casefold(), word)
    groups = []
    for key, word in terms.items():
        points = spellings.get(key, ())
        exact = [(k, alias) for k, alias in points[0].items() if k != key] if len(points) == 1 else []
        aliases = dict(exact[:MAX_EXACT_ALIASES])
        if CHINESE_SEARCH_FRAGMENT.fullmatch(key):
            # A known term containing the fragment can supply its other spellings.
            related = {name: text for vocabulary in vocabularies if any(key in name for name in vocabulary)
                       for name, text in vocabulary.items() if key not in name}
            for alias in sorted(related, key=lambda term: (len(term), term)):
                if len(aliases) >= MAX_ALTERNATIVES:
                    break
                if alias not in aliases:
                    aliases[alias] = related[alias]
        groups.append((word, *aliases.values()))
    # On an empty result, the UI can offer the longest recognized Chinese term.
    suggestions = (word for word in spellings if word != keyword and CHINESE_COURSE_TERM.fullmatch(word) and word in keyword)
    suggestion = min(suggestions, key=lambda word: (-len(word), keyword.index(word)), default=None)
    return groups, suggestion


def english_alias_pattern(alias):
    if alias.isascii() and re.search(r'[A-Za-z0-9]', alias):
        phrase = r'\s+'.join(map(re.escape, alias.split()))
        return rf'(?<![A-Za-z0-9_]){phrase}(?![A-Za-z0-9_])'
    return None


def history_excerpt_pattern(groups):
    direct = {word for literal, *_ in groups for word in (literal, *literal.split())}
    aliases = {alias for _, *related in groups for alias in related}
    words = sorted(direct | aliases, key=lambda word: (-len(word), word))
    patterns = [re.escape(word) if word in direct else english_alias_pattern(word) or re.escape(word)
                for word in words]
    return re.compile('|'.join(patterns), re.IGNORECASE) if patterns else None


def history_excerpt(content, pattern):
    """Return plain-text segments with context around the first visible hit."""
    text = ' '.join(content.split())
    first = pattern.search(text)
    start = max(0, first.start() - 48) if first else 0
    end = max(start + EXCERPT_LENGTH, first.end()) if first else EXCERPT_LENGTH
    # Include an anchored term in full, even if the match extends past the normal window.
    snippet = ('…' if start else '') + text[start:end] + ('…' if end < len(text) else '')
    segments = []
    cursor = 0
    for match in pattern.finditer(snippet):
        if cursor < match.start():
            segments.append({'text': snippet[cursor:match.start()], 'match': False})
        segments.append({'text': match.group(), 'match': True})
        cursor = match.end()
    if cursor < len(snippet):
        segments.append({'text': snippet[cursor:], 'match': False})
    return segments


def history_query(db, user_id, course_id, args, cutoff=None, *, match_groups=None, sort='recent', role=None):
    if args.start_time and args.end_time and args.start_time > args.end_time:
        raise HTTPException(422, '开始时间不能晚于结束时间')
    ids = valid_tags(db, course_id, args.knowledge_point_ids)
    q = select(Message).join(Conversation).join(Course).where(
        Course.user_id == user_id, Conversation.course_id == course_id, Message.status == 'success')
    if args.start_time:
        q = q.where(Message.created_at >= args.start_time)
    if args.end_time:
        q = q.where(Message.created_at <= args.end_time)
    if role:
        q = q.where(Message.role == role)
    if args.keyword:
        groups = match_groups if match_groups is not None else [(word,) for word in dict.fromkeys(args.keyword.split())]
        direct_matches = []
        for literal, *aliases in groups:
            direct = and_(*(Message.content.icontains(part, autoescape=True) for part in literal.split()))
            direct_matches.append(direct)
            matches = [direct]
            for alias in aliases:
                pattern = english_alias_pattern(alias)
                matches.append(Message.content.regexp_match(pattern, flags='i') if pattern
                               else Message.content.icontains(alias, autoescape=True))
            q = q.where(or_(*matches))
        if sort == 'relevance' and groups:
            score = sum(case((match, 1), else_=0) for match in direct_matches)
            if ' ' in args.keyword:
                phrase = Message.content.icontains(args.keyword, autoescape=True)
                score += case((phrase, len(groups) + 1), else_=0)
            q = q.order_by(score.desc())
    if ids:
        q = q.where(Message.id.in_(select(MessageKnowledgePoint.message_id).where(MessageKnowledgePoint.knowledge_point_id.in_(ids))))
    if cutoff:
        q = q.where(or_(Message.created_at < cutoff.created_at, and_(Message.created_at == cutoff.created_at, Message.id < cutoff.id)))
    if sort == 'oldest':
        return q.order_by(Message.created_at.asc(), Message.id.asc())
    return q.order_by(Message.created_at.desc(), Message.id.desc())
