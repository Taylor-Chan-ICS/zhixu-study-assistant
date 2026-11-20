"""Generate the current Chen conceptual views. Optional PNG output needs Pillow.
Run: python scripts/draw_chen.py --png
"""
import argparse
import math
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class Diagram:
    def __init__(self, title, subtitle, height):
        self.title,self.subtitle,self.height=title,subtitle,height
        self.nodes={};self.edges=[];self.notes=[]

    def node(self, key, label, x, y, kind='entity', pk=False):
        w,h={'entity':(184,68),'relation':(116,78),'attribute':(186,58)}[kind]
        if kind=='entity' and len(label)>6:w=224
        self.nodes[key]=(label,x,y,w,h,kind,pk)
        return key

    def attrs(self, entity, items):
        for i,(label,x,y) in enumerate(items):
            k=entity+'-a'+str(i)
            self.node(k,label.lstrip('*'),x,y,'attribute',label.startswith('*'))
            self.edges.append((entity,k,'',None))

    def rel(self, key, label, x, y, a, b, ca='1', cb='N'):
        self.node(key,label,x,y,'relation')
        self.edges.extend([(a,key,ca,None),(key,b,cb,None)])

    def boundary(self,key,toward):
        _,x,y,w,h,kind,_=self.nodes[key];dx,dy=toward[0]-x,toward[1]-y
        if kind=='attribute': t=1/math.sqrt((dx/(w/2))**2+(dy/(h/2))**2)
        elif kind=='relation': t=1/(abs(dx)/(w/2)+abs(dy)/(h/2))
        else: t=min(w/2/abs(dx) if dx else float('inf'),h/2/abs(dy) if dy else float('inf'))
        return x+dx*t,y+dy*t

    def save(self, stem, png):
        out=ROOT/'docs';out.mkdir(exist_ok=True)
        svg=[f'<svg xmlns="http://www.w3.org/2000/svg" width="2200" height="{self.height}" viewBox="0 0 2200 {self.height}">',
             '<rect width="100%" height="100%" fill="white"/>']
        draw=None
        if png:
            from PIL import Image,ImageDraw,ImageFont
            im=Image.new('RGB',(2200,self.height),'white');draw=ImageDraw.Draw(im)
            fontpath='C:/Windows/Fonts/simsun.ttc'
            fonts={s:ImageFont.truetype(fontpath,s) for s in [23,26,28,36]}
        def text(x,y,label,size=28,pk=False):
            svg.append(f'<text x="{x}" y="{y}" text-anchor="middle" dominant-baseline="central" font-family="SimSun,Songti SC,serif" font-size="{size}"'+(' text-decoration="underline"' if pk else '')+f'>{escape(label)}</text>')
            if draw:
                f=fonts[size];box=draw.textbbox((0,0),label,font=f);tw=box[2]-box[0];th=box[3]-box[1]
                draw.text((x-tw/2,y-th/2-box[1]),label,font=f,fill='black')
                if pk:draw.line((x-tw/2,y+th/2+3,x+tw/2,y+th/2+3),fill='black',width=1)
        text(1100,44,self.title,36);text(1100,94,self.subtitle,23)
        for a,b,card,_ in self.edges:
            na,nb=self.nodes[a],self.nodes[b]
            p=self.boundary(a,(nb[1],nb[2]));q=self.boundary(b,(na[1],na[2]))
            svg.append(f'<line x1="{p[0]}" y1="{p[1]}" x2="{q[0]}" y2="{q[1]}" stroke="black" stroke-width="1.5"/>')
            if draw:draw.line((*p,*q),fill='black',width=2)
            if card:
                # Place cardinality beside its entity end, away from the connector.
                entity_end=p if na[5]=='entity' else q
                other=q if na[5]=='entity' else p
                dx,dy=other[0]-entity_end[0],other[1]-entity_end[1];length=math.hypot(dx,dy)
                x=entity_end[0]+dx/length*31-dy/length*19;y=entity_end[1]+dy/length*31+dx/length*19
                text(x,y,card,26)
        for label,x,y,w,h,kind,pk in self.nodes.values():
            if kind=='entity':
                svg.append(f'<rect x="{x-w/2}" y="{y-h/2}" width="{w}" height="{h}" fill="white" stroke="black" stroke-width="1.5"/>')
                if draw:draw.rectangle((x-w/2,y-h/2,x+w/2,y+h/2),fill='white',outline='black',width=2)
            elif kind=='attribute':
                svg.append(f'<ellipse cx="{x}" cy="{y}" rx="{w/2}" ry="{h/2}" fill="white" stroke="black" stroke-width="1.5"/>')
                if draw:draw.ellipse((x-w/2,y-h/2,x+w/2,y+h/2),fill='white',outline='black',width=2)
            else:
                points=[(x-w/2,y),(x,y-h/2),(x+w/2,y),(x,y+h/2)]
                svg.append('<polygon points="'+' '.join(f'{a},{b}' for a,b in points)+'" fill="white" stroke="black" stroke-width="1.5"/>')
                if draw:draw.polygon(points,fill='white');draw.line(points+[points[0]],fill='black',width=2)
            text(x,y,label,26 if len(label)>6 else 28,pk)
        for i,note in enumerate(self.notes):text(1100,self.height-92+i*34,note,23)
        svg.append('</svg>');(out/(stem+'.svg')).write_text('\n'.join(svg),encoding='utf-8')
        if draw:im.save(out/(stem+'.png'))
        print(stem)

def diagrams():
    d=Diagram('图 1　用户、课程与学习问答','矩形：实体　菱形：联系　椭圆：主要属性　下划线：主键　1 / M / N：最大基数',1530)
    for k,l,x,y in [('u','用户',300,350),('c','课程',950,350),('k','知识点',1700,350),('v','会话',950,850),('m','消息',1700,850)]:d.node(k,l,x,y)
    d.attrs('u',[('*用户编号',130,180),('登录名',350,180),('回答偏好',550,180)])
    d.attrs('c',[('*课程编号',770,180),('课程名称',970,180),('课程说明',1190,180)])
    d.attrs('k',[('*知识点编号',1500,180),('知识点名称',1720,180),('分组',1940,180)])
    d.attrs('v',[('*会话编号',730,1040),('标题',950,1040),('创建时间',1170,1040)])
    d.attrs('m',[('*消息编号',1480,1040),('角色',1700,1040),('正文',1920,1040)])
    d.rel('owns','拥有',625,350,'u','c');d.rel('defines','定义',1325,350,'c','k')
    d.rel('convs','包含',950,600,'c','v');d.rel('msgs','包含',1325,850,'v','m')
    d.rel('tags','标注',1700,600,'m','k','M','N');d.attrs('tags',[('标签来源',1990,600)])
    for k,l,x in [('mq','消息（提问）',260),('ma','消息（回答）',940),('mr','消息（回答）',1260),('ms','消息（来源）',1940)]:d.node(k,l,x,1280)
    d.rel('reply','回复',600,1280,'mq','ma','1','1');d.rel('ref','引用',1600,1280,'mr','ms','M','N')
    d.notes=['同名实体为同一实体的不同视图；回复与引用的端点文字表示消息角色。','仅用单线表示联系；可选参与及完整字段见数据字典。回复双方最多各一条，允许未回复。'];yield d,'ER-Chen-01-chat'

    d=Diagram('图 2　课程资料、整理任务与知识证据','实体与联系均为单边框；联系端点采用单条连接线。',1680)
    for k,l,x,y in [('c','课程',300,330),('f','资料',1000,330),('ch','文本片段',1700,330),('t','学习任务',300,850),('e','知识证据',1000,850),('k','知识点',1700,850),('m','消息',1000,1360)]:d.node(k,l,x,y)
    for k,items in {'c':[('*课程编号',300,180)],'f':[('*资料编号',780,180),('文件名',1000,180),('校验摘要',1220,180)],'ch':[('*片段编号',1500,180),('位置',1720,180),('正文',1940,180)],'t':[('*任务编号',100,1050),('任务种类',320,1050),('状态',540,1050)],'e':[('*证据编号',760,1050),('来源快照',1240,1050)],'k':[('*知识点编号',1580,1050),('名称',1820,1050)],'m':[('*消息编号',780,1510),('正文',1000,1510),('角色',1220,1510)]}.items():d.attrs(k,items)
    d.rel('cf','包含',650,330,'c','f');d.rel('fc','分块',1350,330,'f','ch');d.rel('ct','创建',300,590,'c','t')
    d.rel('ft','处理',650,590,'f','t');d.rel('te','产出',650,850,'t','e');d.rel('ke','支持',1350,850,'e','k','N','1')
    d.rel('ce','取自',1350,590,'ch','e');d.rel('me','取自',1000,1110,'e','m','N','1')
    d.notes=['任务种类：课件整理、历史整理、考察生成；历史任务不关联资料。','证据取自消息或文本片段；删除源消息后可保留快照，具体空值与约束见数据字典。'];yield d,'ER-Chen-02-materials'

    d=Diagram('图 3　导入题库与练习记录','多对多的“关联”联系带标签来源属性；关系模式使用关联表实现。',1280)
    for k,l,x,y in [('c','课程',300,330),('b','题库',1000,330),('q','题目',1700,330),('u','用户',300,850),('a','题库作答',1000,850),('k','知识点',1700,850)]:d.node(k,l,x,y)
    for k,items in {'c':[('*课程编号',300,180)],'b':[('*题库编号',780,180),('题库名称',1000,180),('来源文件名',1220,180)],'q':[('*题目编号',1480,180),('题干',1700,180),('题型',1920,180)],'u':[('*用户编号',190,1050),('登录名',410,1050)],'a':[('*作答编号',780,1050),('提交答案',1000,1050),('作答时间',1220,1050)],'k':[('*知识点编号',1590,1050),('名称',1810,1050)]}.items():d.attrs(k,items)
    d.rel('uc','拥有',300,590,'u','c');d.rel('cb','包含',650,330,'c','b');d.rel('bq','收录',1350,330,'b','q')
    d.rel('ua','提交',650,850,'u','a');d.rel('qa','对应',1350,590,'q','a');d.rel('qk','关联',1700,590,'q','k','M','N');d.attrs('qk',[('标签来源',1980,590)])
    d.notes=['题库与作答中冗余保存的 user_id 在物理设计中说明，不重复画成概念属性。','题库参考答案来自导入文件；题库作答允许未评分，区别于图 4 的 AI 考察。'];yield d,'ER-Chen-03-banks'

    d=Diagram('图 4　AI 考察与历次作答','考察题归属种类为 quiz 的学习任务；答案在提交作答后由接口返回。',1280)
    for k,l,x,y in [('c','课程',300,350),('t','学习任务',1000,350),('q','考察题',1700,350),('a','考察作答',1700,900)]:d.node(k,l,x,y)
    for k,items in {'c':[('*课程编号',180,180),('课程名称',420,180)],'t':[('*任务编号',780,180),('任务种类',1000,180),('状态',1220,180)],'q':[('*考察题编号',1480,180),('题干',1700,180),('题型',1920,180),('参考答案',1420,540),('来源快照',1980,540)],'a':[('*作答编号',1480,1090),('提交答案',1700,1090),('判定结果',1920,1090)]}.items():d.attrs(k,items)
    d.rel('ct','创建',650,350,'c','t');d.rel('tq','生成',1350,350,'t','q');d.rel('qa','对应',1700,625,'q','a')
    d.notes=['知识点名称与来源 JSONB 是生成时快照；实体关系、完整属性和实现取舍见数据库设计文档。','同一题允许多次作答；简答判定结果可空。用户归属通过任务所属课程推导。'];yield d,'ER-Chen-04-assessments'

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--png',action='store_true');args=parser.parse_args()
    for diagram,stem in diagrams():diagram.save(stem,args.png)
