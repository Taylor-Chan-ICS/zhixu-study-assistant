"""在独立 PostgreSQL 临时集群核验 SQL、枚举依赖闭包，并调用项目真实解析器。
不执行网站题库导入；不向应用数据库执行题目 SQL。
运行：.venv/bin/python materials/课程资料/核验工具/验证题库.py
"""
import csv,hashlib,itertools,json,re,shutil,subprocess,sys,tempfile,unicodedata
from pathlib import Path
import psycopg2
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
from app.db import Session
from app.imports import parse_upload
from app.models import Question,QuestionBank
from sqlalchemy import select
FILES=sorted((ROOT/'materials/待导入题库').glob('*核验题库.json'))
REPORT=ROOT/'materials/课程资料/自动核验结果.json'
def subsets(u):
 for n in range(len(u)+1):
  yield from (frozenset(x) for x in itertools.combinations(sorted(u),n))
def closure(x,f):
 c=set(x)
 while True:
  old=c.copy()
  for l,r in f:
   if set(l)<=c:c.update(r)
  if old==c:return c
def fd_case(u,f,expected,nf3,bcnf):
 u=set(u);keys=[];closures={}
 for s in subsets(u):
  c=closure(s,f);closures[''.join(sorted(s))]=''.join(sorted(c))
  if c==u and not any(k<=s for k in keys):keys.append(s)
 assert sorted(''.join(sorted(k)) for k in keys)==sorted(expected)
 prime=set().union(*keys);v3=[];vb=[]
 for s in subsets(u):
  c=closure(s,f)
  for a in c-set(s):
   if c!=u:
    vb.append(''.join(sorted(s))+'→'+a)
    if a not in prime:v3.append(''.join(sorted(s))+'→'+a)
 assert (not v3)==nf3 and (not vb)==bcnf
 return dict(keys=expected,prime=''.join(sorted(prime)),closures=closures,in_3NF=not v3,in_BCNF=not vb,violations_3NF=sorted(v3),violations_BCNF=sorted(vb))
def main():
 result={'structure':[],'sql':[],'dependencies':{},'duplicate_review':[]}
 allrows=[]
 for p in FILES:
  rows=json.loads(p.read_text());assert rows
  for q in rows:
   assert set(q)=={'question_type','stem','options','answer','explanation','knowledge_points'}
   assert q['answer'] and q['explanation'] and q['knowledge_points']
   assert q['question_type']=='short_answer' and q['options'] is None
   assert not re.search(r'[\ufffd\ue000-\uf8ff]|&#|<strong>|待补充|暂无答案',json.dumps(q,ensure_ascii=False))
   assert len(q['stem'])>10
  with Session() as db:
   items,errors=parse_upload(db,1,p.name,p.read_bytes());assert not errors,errors
  result['structure'].append(dict(filename=p.name,count=len(rows),bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest(),project_parser_errors=errors))
  allrows.extend(rows)
 norm=lambda s:re.sub(r'\W+','',unicodedata.normalize('NFKC',s)).casefold()
 assert len({norm(q['stem']) for q in allrows})==len(allrows)==28
 with Session() as db:
  old=db.execute(select(Question.stem,QuestionBank.user_id,Question.id).join(QuestionBank).where(~((QuestionBank.user_id==1) & QuestionBank.name.in_([p.stem for p in FILES]) & QuestionBank.source_filename.in_([p.name for p in FILES])))).all()
  for q in allrows:assert all(norm(q['stem'])!=norm(s) for s,_,_ in old)
 result['duplicate_review']={'exact_duplicates':0,'existing_questions_checked':len(old),'semantic_review':'人工逐题比较题目目标；复合 ACID 题与原有单问原子性、隔离性题有知识重叠，但无同一完整任务的重复。'}
 result['dependencies']['6.4']=fd_case('ABCDE',[('B','D'),('DE','C'),('EC','B')],['ABE','ADE','ACE'],True,False)
 result['dependencies']['6.6']=fd_case('ABCDE',[('A','B'),('BC','D'),('DE','A')],['ACE','BCE','CDE'],True,False)
 result['dependencies']['6.7_counterexample']=fd_case('ABC',[('A','B'),('B','C')],['A'],False,False)
 result['dependencies']['6.8_counterexample']=fd_case('ABC',[('AB','C'),('C','B')],['AB','AC'],True,False)
 bindir=Path(shutil.which('initdb')).parent
 def run(args):
  proc=subprocess.run([str(x) for x in args],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
  if proc.returncode:
   print(proc.stdout.decode(errors='replace'),proc.stderr.decode(errors='replace'))
   raise RuntimeError('临时实例命令失败：'+str(args[0]))
 with tempfile.TemporaryDirectory(prefix='dbq-',dir='/tmp') as tmp:
  base=Path(tmp);data=base/'pgdata';sock=base/'socket';sock.mkdir()
  run([bindir/'initdb','-D',data,'-A','trust','-U','bank_verifier','--encoding=UTF8','--no-locale'])
  # 仅私有临时 Unix socket；与网站实例、数据目录完全隔离。
  run([bindir/'pg_ctl','-D',data,'-l',base/'postgres.log','-o',f"-F -k {sock} -p 55439 -c listen_addresses=''",'-w','start'])
  try:
   conn=psycopg2.connect(dbname='postgres',user='bank_verifier',host=str(sock),port=55439)
   with conn,conn.cursor() as c:
    c.execute('select version()');result['postgres_version']=c.fetchone()[0]
    c.execute("CREATE TABLE SPJ(SNO text,PNO text,JNO text,QTY integer); INSERT INTO SPJ VALUES ('S1','P1','J1',10),('S1','P2','J1',20),('S2','P1','J2',30),('S3','P1','J1',40); CREATE TABLE P(PNO text PRIMARY KEY,PNAME text,COLOR text,WEIGHT integer); INSERT INTO P VALUES ('P1','甲','红',1),('P2','乙','绿',2),('P3','丙','红',3),('P4','丁',NULL,4);")
    a=json.loads(FILES[0].read_text());b=json.loads(FILES[1].read_text())
    c.execute(a[4]['answer']);got=c.fetchall();assert set(got)=={('S1',),('S3',)} and len(got)==2
    result['sql'].append({'question':'01至06章#5','result':got,'case':'多零件重复、非目标工程、多个供应商'})
    c.execute('SAVEPOINT no_match');c.execute("DELETE FROM SPJ WHERE JNO='J1'");c.execute(a[4]['answer']);assert c.fetchall()==[];c.execute('ROLLBACK TO SAVEPOINT no_match')
    c.execute(a[5]['answer']);assert c.rowcount==2;c.execute('SELECT PNO,COLOR FROM P ORDER BY PNO');got=c.fetchall();assert got==[('P1','蓝'),('P2','绿'),('P3','蓝'),('P4',None)]
    result['sql'].append({'question':'01至06章#6','result':got,'case':'红色两行修改，绿色与 NULL 保持'})
    c.execute(a[6]['answer']);c.execute("SELECT * FROM SPJ WHERE SNO='S2' AND JNO='J6'");got=c.fetchall();assert got==[('S2','P4','J6',200)]
    result['sql'].append({'question':'01至06章#7','result':got,'case':'逐列核对 SNO/PNO/JNO/QTY'})
    vals=['TRUE','FALSE','NULL'];truth=[]
    expected_and=[[True,False,None],[False,False,False],[None,False,None]]
    expected_or=[[True,True,True],[True,False,None],[True,None,None]]
    for i,x in enumerate(vals):
     for j,y in enumerate(vals):
      c.execute(f'SELECT {x} AND {y}, {x} OR {y}');v=c.fetchone();assert v==(expected_and[i][j],expected_or[i][j]);truth.append([x,y,*v])
    c.execute('SELECT NOT NULL::boolean, NULL::int = 1, NULL::text = \'\'');assert c.fetchone()==(None,None,None)
    result['sql'].append({'question':'01至06章#9','three_valued_logic':truth})
    c.execute("CREATE TABLE Course(Cno text PRIMARY KEY,Cname text UNIQUE); CREATE TABLE Prerequisite(Cno text REFERENCES Course,PreCno text REFERENCES Course); INSERT INTO Course VALUES ('DB','数据库系统概论'),('DS','数据结构'),('DM','离散数学'),('PR','程序设计'); INSERT INTO Prerequisite VALUES ('DB','DS'),('DB','DM'),('DS','PR'),('DM','PR');")
    c.execute(b[2]['answer']);got=c.fetchall();assert got==[('DM','离散数学'),('DS','数据结构'),('PR','程序设计')]
    result['sql'].append({'question':'07至12章#3','result':got,'case':'多直接先修、两条路径共享间接先修'})
    c.execute('SAVEPOINT recursive_edges');c.execute("DELETE FROM Prerequisite");c.execute(b[2]['answer']);assert c.fetchall()==[];c.execute('ROLLBACK TO SAVEPOINT recursive_edges')
    c.execute("INSERT INTO Course VALUES ('BASIC','基础'); INSERT INTO Prerequisite VALUES ('PR','BASIC')");c.execute(b[2]['answer']);got=c.fetchall();assert got[0]==('BASIC','基础') and len(got)==4
    result['sql'].append({'question':'07至12章#3','additional_cases':'空先修集、三级先修链均通过'})
   conn.close()
  finally:run([bindir/'pg_ctl','-D',data,'-m','fast','-w','stop'])
 result['status']='passed';REPORT.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n');print(json.dumps({'status':'passed','questions':28,'sql_checks':len(result['sql']),'fd_cases':4},ensure_ascii=False))
if __name__=='__main__':main()
