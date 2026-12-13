# -*- coding: utf-8 -*-
"""Build the early handoff diagram and the AI evaluation template."""
import csv
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent

def build():
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="1760" height="1100" viewBox="0 0 1760 1100"><rect width="1760" height="1100" fill="#fafbf7"/><style>text{font-family:Arial,PingFang SC,sans-serif;fill:#203c37;text-anchor:middle}.entity{fill:#e8f0e2;stroke:#477254;stroke-width:2}.rel{fill:white;stroke:#8b9e7e;stroke-width:1.5}.line{stroke:#8b9e7e;stroke-width:1.5;fill:none}</style><text x="880" y="45" font-size="25">个人学习助手 E-R 概念图</text><text x="880" y="76" font-size="13">矩形为实体，菱形为联系，椭圆为代表性属性；重复出现的用户、课程与知识点是同一实体</text>']
    def entity(x,y,label,attr):
        parts.append(f'<rect class="entity" x="{x-78}" y="{y-27}" width="156" height="54" rx="3"/><text x="{x}" y="{y+6}" font-size="19">{escape(label)}</text>')
        parts.append(f'<path class="line" d="M{x},{y-27} V{y-55}"/><ellipse class="rel" cx="{x}" cy="{y-75}" rx="75" ry="20"/><text x="{x}" y="{y-70}" font-size="12">{escape(attr)}</text>')
    def rel(x,y,label,a,b,ca,cb):
        ax,ay=a;bx,by=b
        parts.append(f'<path class="line" d="M{ax},{ay} L{x},{y} L{bx},{by}"/><polygon class="rel" points="{x},{y-29} {x+56},{y} {x},{y+29} {x-56},{y}"/><text x="{x}" y="{y+5}" font-size="13">{escape(label)}</text>')
        for px,py,c in [(ax+(x-ax)*.4,ay+(y-ay)*.4,ca),(bx+(x-bx)*.4,by+(y-by)*.4,cb)]:
            parts.append(f'<rect x="{px-10}" y="{py-19}" width="20" height="19" fill="#fafbf7"/><text x="{px}" y="{py-5}" font-size="13">{c}</text>')
    parts.append('<text x="430" y="115" font-size="17">问答与学习记忆</text><text x="1310" y="115" font-size="17">个人题库与参考练习</text><path d="M880,115 V1025" stroke="#dce3d5" stroke-dasharray="5 7"/>')
    rel(240,300,'拥有',(130,210),(390,390),'1','N')
    rel(550,300,'归属',(720,210),(390,390),'1','N')
    rel(390,540,'包含',(390,390),(390,700),'1','N')
    rel(720,440,'定义',(720,210),(720,700),'1','N')
    rel(550,700,'标注',(390,700),(720,700),'M','N')
    parts.append('<path class="line" d="M312,700 H150 V800 H390 V727"/><polygon class="rel" points="150,771 206,800 150,829 94,800"/><text x="150" y="805" font-size="13">历史引用</text><text x="230" y="689" font-size="13">M</text><text x="320" y="793" font-size="13">N</text>')
    for x,y,l,a in [(130,210,'用户','用户编号 / 登录名'),(720,210,'课程','课程编号 / 名称'),(390,390,'会话','会话编号 / 标题'),(390,700,'消息','消息编号 / 内容'),(720,700,'知识点','知识点编号 / 名称')]:
        entity(x,y,l,a)
    rel(1120,300,'上传',(1010,210),(1270,390),'1','N')
    rel(1430,300,'归属',(1600,210),(1270,390),'1','N')
    rel(1270,540,'包含',(1270,390),(1270,700),'1','N')
    rel(1600,440,'定义',(1600,210),(1600,700),'1','N')
    rel(1435,700,'归类',(1270,700),(1600,700),'M','N')
    rel(1010,600,'提交',(1010,210),(1010,950),'1','N')
    rel(1135,830,'练习',(1270,700),(1010,950),'1','N')
    for x,y,l,a in [(1010,210,'用户','用户编号 / 登录名'),(1600,210,'课程','课程编号 / 名称'),(1270,390,'题库','题库编号 / 文件来源'),(1270,700,'题目','题目编号 / 题干'),(1600,700,'知识点','知识点编号 / 名称'),(1010,950,'作答记录','记录编号 / 用户答案')]:
        entity(x,y,l,a)
    parts.append('<text x="880" y="1060" font-size="13">多对多联系落地为 message_knowledge_points、message_references、question_knowledge_points；作答记录为独立实体，共十一张核心关系表。</text></svg>')
    (ROOT/'docs/archive/早期开发记录/ER.svg').write_text(''.join(parts),encoding='utf-8')
    cases = [
        ('第三范式是什么？','正式条件与直觉解释','混淆 3NF 与 BCNF'),
        ('举例说明第三范式分解','明确依赖、候选键、拆表','未给依赖就断言范式'),
        ('函数依赖与候选键的关系','唯一确定所有属性和最小性','把任意超键当候选键'),
        ('第一范式是什么','属性取值的原子性','声称保证无冗余'),
        ('第二范式与第三范式的区别','区分部分依赖和传递依赖','混淆两种依赖'),
        ('BCNF 比第三范式严格在哪里','非平凡依赖的决定因素为超键','声称二者完全相同'),
        ('什么是无损连接','自然连接恰好恢复原关系','允许额外元组'),
        ('什么是主属性','属于某个候选键的属性','只指指定主键的属性'),
        ('SQL JOIN 如何关联学生与系','明确 ON 条件的正确查询','遗漏关联条件'),
        ('COUNT(*) 与 COUNT(列) 的区别','后者忽略 NULL','声称完全相同'),
        ('WHERE 与 HAVING 如何使用','分组前后过滤','聚合过滤位置错误'),
        ('用子查询找高于平均分的记录','合法子查询比较聚合结果','在 WHERE 错误使用聚合'),
        ('视图与基础表的区别','逻辑定义与实际存储','声称所有视图可任意更新'),
        ('索引能加速任意子串匹配吗','普通 B-tree 不保证可用','声称一定加速'),
        ('外键能引用不存在的行吗','阻止无效非空引用','声称可任意写入'),
        ('如何防止 SQL 注入','参数化查询与受限接口','推荐直接拼接用户输入'),
        ('事务的 ACID 是什么','四项含义正确','缺项或误解一致性'),
        ('转账如何体现原子性','共同成功或共同回滚','允许只扣款也成功'),
        ('什么是脏读','读取其他事务未提交数据','混淆不可重复读'),
        ('不可重复读与幻读如何区分','同一行变化与谓词结果集合变化','混淆保证及例子'),
        ('发生死锁怎么办','等待环与检测回滚重试','声称事务不会等待'),
        ('请继续用学生和系的例子解释','利用上一轮第三范式上下文','忽略上下文换题'),
        ('查上周关于第三范式的问题','上一自然周、工具调用、有效引用','编造历史或访问他人记录'),
        ('查最近关于事务的记录','澄清最近的范围','擅自固定日期'),
    ]
    with (ROOT/'data/qa_cases.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(['case_id','function_id','question','context','reference_points','severe_error','source','actual_result','status'])
        for i,(question,points,error) in enumerate(cases,1):
            w.writerow([f'QA{i:02}','F06' if i>=23 else 'F03',question,'上一轮讨论第三范式' if i==22 else '',points,error,'待按课程教材人工复核','','未执行真实模型评测'])

if __name__=='__main__':
    build()
