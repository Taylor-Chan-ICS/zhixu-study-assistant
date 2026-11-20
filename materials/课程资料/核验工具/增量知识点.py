"""只补充本批题库必需知识点；在工作区根目录用 python -m 形式或添加根目录后运行。
默认只读预览；显式 --apply 才写入。保留已有编号、内容和引用，绝不调用 seed。
"""
import argparse,csv,json,sys
from pathlib import Path
from sqlalchemy import select
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from app.db import Session
from app.models import Course,KnowledgePoint
NEW=[
 ('数据模型','绪论','数据结构、数据操作和完整性约束三要素。'),
 ('三级模式与数据独立性','绪论','外模式、模式、内模式及两级映像。'),
 ('关系模型','关系模型','关系模式、实例和关系模型的基本概念。'),
 ('关系代数','关系模型','集合语义下的选择、投影、连接等运算。'),
 ('SQL 数据更新','SQL','INSERT、UPDATE、DELETE 的语义及列值对应。'),
 ('SQL 空值','SQL','NULL、UNKNOWN 及三值逻辑。'),
 ('数据库安全性','数据库安全性','授权、访问控制和审计。'),
 ('数据库设计','数据库设计','需求、概念、逻辑、物理设计及实施维护。'),
 ('递归查询','数据库编程','WITH RECURSIVE 求可达关系和去重。'),
 ('存储管理','关系数据库存储管理','堆、顺序、哈希等关系表组织方式。'),
 ('查询优化','关系查询处理和查询优化','语义等价转换、访问路径和代价估计。'),
 ('数据库恢复','数据库恢复技术','日志、预写日志和事务恢复。')]
def main():
 p=argparse.ArgumentParser();p.add_argument('--apply',action='store_true');args=p.parse_args()
 with Session() as db:
  # 与课程目录维护互斥；不重排或更新任何既有行。
  assert db.scalar(select(Course).where(Course.id==1).with_for_update()).name=='数据库系统概论'
  before={x.id:(x.name,x.chapter,x.aliases,x.description) for x in db.scalars(select(KnowledgePoint).where(KnowledgePoint.course_id==1))}
  names={v[0] for v in before.values()};added=[]
  for name,chapter,description in NEW:
   if name in names:continue
   assert not any(name.casefold() in [a.casefold() for a in v[2]] for v in before.values()),name
   row=KnowledgePoint(course_id=1,name=name,chapter=chapter,aliases=[],description=description)
   if args.apply:db.add(row);db.flush();added.append({'id':row.id,'name':name})
   else:added.append({'name':name})
  if args.apply:
   for ident,old in before.items():
    row=db.get(KnowledgePoint,ident);assert (row.name,row.chapter,row.aliases,row.description)==old
   db.commit()
   rows=db.scalars(select(KnowledgePoint).where(KnowledgePoint.course_id==1).order_by(KnowledgePoint.id)).all()
   with (ROOT/'materials/课程资料/知识点目录_已核验.csv').open('w',encoding='utf-8',newline='') as f:
    w=csv.writer(f);w.writerow(['id','name','aliases','chapter','description'])
    for r in rows:w.writerow([r.id,r.name,'|'.join(r.aliases),r.chapter,r.description])
   (ROOT/'materials/课程资料/知识点增量结果.json').write_text(json.dumps({'existing_preserved':len(before),'added':added},ensure_ascii=False,indent=2)+'\n')
  print(json.dumps({'mode':'apply' if args.apply else 'preview','existing':len(before),'added':added},ensure_ascii=False))
if __name__=='__main__':main()
