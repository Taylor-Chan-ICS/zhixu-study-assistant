"""Starter metadata for the default course; never synthetic learning history."""

DEFAULT_COURSE_NAME = '数据库系统概论'
DEFAULT_COURSE_DESCRIPTION = '关系数据理论 · SQL · 事务管理'

# These are the same introductory topics used by the existing database-course
# demonstration. Each account receives its own rows and can maintain them later.
DEFAULT_KNOWLEDGE_POINTS = (
    ('函数依赖', ('FD',), '关系数据理论'),
    ('候选键', ('候选码',), '关系数据理论'),
    ('主属性', (), '关系数据理论'),
    ('第一范式', ('1NF',), '关系数据理论'),
    ('第二范式', ('2NF',), '关系数据理论'),
    ('第三范式', ('3NF',), '关系数据理论'),
    ('BCNF', ('巴斯范式',), '关系数据理论'),
    ('无损连接', (), '关系数据理论'),
    ('SELECT 查询', ('SELECT',), 'SQL'),
    ('连接查询', ('JOIN',), 'SQL'),
    ('聚合函数', ('COUNT', 'SUM'), 'SQL'),
    ('分组查询', ('GROUP BY',), 'SQL'),
    ('子查询', (), 'SQL'),
    ('完整性约束', ('CHECK',), 'SQL'),
    ('索引', ('B-tree',), 'SQL'),
    ('视图', ('VIEW',), 'SQL'),
    ('事务', ('ACID',), '事务管理'),
    ('原子性', (), '事务管理'),
    ('隔离性', (), '事务管理'),
    ('持久性', (), '事务管理'),
    ('脏读', (), '事务管理'),
    ('不可重复读', (), '事务管理'),
    ('幻读', (), '事务管理'),
    ('死锁', (), '事务管理'),
)
