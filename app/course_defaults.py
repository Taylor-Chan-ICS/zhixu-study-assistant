"""The numbered database-course syllabus and search terms used by older records."""
import re
from dataclasses import dataclass
from pathlib import Path

DEFAULT_COURSE_NAME = '数据库系统概论'
DEFAULT_COURSE_DESCRIPTION = '数据库系统基础 · 数据库设计与应用 · 数据库管理系统原理'
SYLLABUS = Path(__file__).resolve().parents[1] / '数据库系统概论_知识点清单.md'

# These terms resolve existing imports and learning records to a syllabus item.
# Some old tags denoted a whole topic (e.g. ACID), not a separate syllabus item.
ALIASES = {
    8: ('数据模型',), 14: ('三级模式',), 15: ('三级模式与数据独立性',),
    20: ('主属性',), 22: ('关系代数',),
    41: ('索引',), 43: ('SELECT 查询', 'SELECT'), 51: ('聚合函数', 'COUNT', 'SUM'),
    52: ('分组查询', 'GROUP BY'), 54: ('连接查询', 'JOIN'), 58: ('子查询',),
    66: ('SQL 空值',), 70: ('视图', 'VIEW'), 71: ('数据库安全性',),
    83: ('完整性约束', 'CHECK'), 95: ('第一范式', '1NF'),
    99: ('函数依赖', 'FD'), 104: ('候选键', '候选码'),
    109: ('第二范式', '2NF'), 110: ('第三范式', '3NF'),
    111: ('BCNF', '巴斯范式'), 120: ('无损连接',), 129: ('数据库设计',),
    167: ('存储管理',), 170: ('B-tree',), 178: ('SQL 数据更新',),
    193: ('查询优化',), 206: ('事务',), 207: ('原子性', '隔离性', '持久性', 'ACID'),
    213: ('数据库恢复',), 224: ('幻读',), 225: ('不可重复读',), 227: ('脏读',),
}


@dataclass(frozen=True)
class SyllabusPoint:
    number: int
    name: str
    chapter: str
    description: str

    def fields(self):
        return dict(catalog_number=self.number, name=self.name, chapter=self.chapter,
                    description=self.description, aliases=list(ALIASES.get(self.number, ())))


def read_syllabus():
    points = []
    names = set()
    part = chapter = section = ''
    for line in SYLLABUS.read_text(encoding='utf-8-sig').splitlines():
        line = line.strip()
        if line == '## 原文勘误提示':
            break
        if line.startswith('## '):
            part, chapter, section = line[3:], '', ''
        elif line.startswith('### '):
            number, title = line[4:].split('. ', 1)
            chapter, section = f'第{int(number)}章 {title}', ''
        elif line.startswith('**') and line.endswith('**'):
            section = line[2:-2]
        elif line.startswith('- '):
            match = re.fullmatch(r'- (\d{3})\s+(.+)', line)
            if not match or not part or not chapter or int(match[1]) != len(points) + 1 or match[2] in names:
                raise ValueError(f'知识点清单条目无效：{line}')
            names.add(match[2])
            points.append(SyllabusPoint(int(match[1]), match[2], chapter, ' · '.join(filter(None, (part, section)))))
    if len(points) != 254:
        raise ValueError('数据库系统概论预置清单应含 001 至 254 项')
    return tuple(points)


DEFAULT_KNOWLEDGE_POINTS = read_syllabus()
