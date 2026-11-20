"""Bounded Chen ER data and an offline, escaped SVG renderer.

The model supplies concepts, never drawing markup. This teaching renderer uses
strong entities, simple attributes and one binary relationship per entity pair.
"""
from dataclasses import dataclass
from html import escape
from itertools import permutations
import math
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class DiagramInput(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)


def _label(value):
    if any(ord(c) < 32 or ord(c) == 127 for c in value):
        raise ValueError('图中文字不能包含控制字符或换行')
    return value


class ChenAttribute(DiagramInput):
    name: str = Field(min_length=1, max_length=20)
    key: bool = Field(default=False, strict=True)
    _name = field_validator('name')(_label)


class ChenEntity(DiagramInput):
    id: str = Field(pattern=r'^[A-Za-z][A-Za-z0-9_]{0,31}$')
    name: str = Field(min_length=1, max_length=20)
    attributes: list[ChenAttribute] = Field(min_length=1, max_length=6)
    _name = field_validator('name')(_label)

    @model_validator(mode='after')
    def attributes_valid(self):
        if len({a.name.casefold() for a in self.attributes}) != len(self.attributes):
            raise ValueError('同一实体的属性名称不能重复')
        if not any(a.key for a in self.attributes):
            raise ValueError('强实体至少需要一个标识属性')
        return self


class ChenParticipant(DiagramInput):
    entity: str = Field(pattern=r'^[A-Za-z][A-Za-z0-9_]{0,31}$')
    cardinality: Literal['1', 'M', 'N']

    @field_validator('cardinality', mode='before')
    @classmethod
    def upper_cardinality(cls, value):
        return value.strip().upper() if isinstance(value, str) else value


class ChenRelationship(DiagramInput):
    id: str = Field(pattern=r'^[A-Za-z][A-Za-z0-9_]{0,31}$')
    name: str = Field(min_length=1, max_length=20)
    participants: list[ChenParticipant] = Field(min_length=2, max_length=2)
    attributes: list[ChenAttribute] = Field(default_factory=list, max_length=3)
    _name = field_validator('name')(_label)

    @model_validator(mode='after')
    def attributes_valid(self):
        if len({a.name.casefold() for a in self.attributes}) != len(self.attributes):
            raise ValueError('同一联系的属性名称不能重复')
        if any(a.key for a in self.attributes):
            raise ValueError('本示例只给实体的标识属性加下划线')
        return self


class ChenDiagram(DiagramInput):
    kind: Literal['chen_er'] = 'chen_er'
    title: str = Field(min_length=1, max_length=80)
    entities: list[ChenEntity] = Field(min_length=2, max_length=4)
    relationships: list[ChenRelationship] = Field(min_length=1, max_length=4)
    _title = field_validator('title')(_label)

    @model_validator(mode='after')
    def graph_valid(self):
        identifiers = [e.id for e in self.entities] + [r.id for r in self.relationships]
        if len(set(identifiers)) != len(identifiers):
            raise ValueError('实体与联系的标识符不能重复')
        entity_ids = {e.id for e in self.entities}
        pairs, links = set(), {eid: set() for eid in entity_ids}
        for relation in self.relationships:
            a, b = (p.entity for p in relation.participants)
            if a not in entity_ids or b not in entity_ids:
                raise ValueError('联系只能引用本图中存在的实体')
            if a == b:
                raise ValueError('本教学示例暂不支持同一实体的递归联系')
            pair = frozenset((a, b))
            if pair in pairs:
                raise ValueError('本教学示例每对实体只支持一个联系，请分别绘制不同联系的示例')
            pairs.add(pair)
            links[a].add(b)
            links[b].add(a)
        visited, todo = set(), [next(iter(entity_ids))]
        while todo:
            current = todo.pop()
            if current not in visited:
                visited.add(current)
                todo.extend(links[current] - visited)
        if visited != entity_ids:
            raise ValueError('教学示例中的实体应通过联系构成一个连通图')
        return self


@dataclass(frozen=True)
class Node:
    id: str
    kind: str
    x: float
    y: float
    w: float
    h: float
    label: str
    key: bool = False

    def boundary(self, target):
        dx, dy = target[0] - self.x, target[1] - self.y
        if dx == dy == 0:
            return self.x, self.y
        if self.kind == 'attribute':
            scale = 1 / math.sqrt((dx / (self.w / 2)) ** 2 + (dy / (self.h / 2)) ** 2)
        elif self.kind == 'relationship':
            scale = 1 / (abs(dx) / (self.w / 2) + abs(dy) / (self.h / 2))
        else:
            scale = min(self.w / (2 * abs(dx)) if dx else math.inf,
                        self.h / (2 * abs(dy)) if dy else math.inf)
        return self.x + dx * scale, self.y + dy * scale


def _text_width(value, font=20):
    # CJK/full-width text takes one em; Latin identifiers take roughly half.
    return sum(font * (0.6 if ord(c) < 128 else 1) for c in value)


def _entity(e, x, y):
    return Node(e.id, 'entity', x, y, max(160, _text_width(e.name) + 46), 66, e.name)


def _attribute(owner, index, attribute, x, y):
    return Node(f'{owner}:a{index}', 'attribute', x, y,
                max(112, _text_width(attribute.name) + 46), 60, attribute.name, attribute.key)


def _relationship(r, x, y):
    return Node(r.id, 'relationship', x, y, max(154, 2 * (_text_width(r.name) + 26)), 108, r.name)


def _overlaps(a, b, margin=22):
    return abs(a.x-b.x) < (a.w+b.w)/2 + margin and abs(a.y-b.y) < (a.h+b.h)/2 + margin


def _crosses(a, b, c, d):
    def side(p, q, r):
        return (q[0]-p[0])*(r[1]-p[1]) - (q[1]-p[1])*(r[0]-p[0])
    return side(a,b,c)*side(a,b,d) < -1e-6 and side(c,d,a)*side(c,d,b) < -1e-6


def _circle_order(diagram):
    ids = [e.id for e in diagram.entities]
    pairs = [tuple(p.entity for p in r.participants) for r in diagram.relationships]
    best = None
    for order in permutations(ids):
        if order[0] != ids[0]:
            continue
        points = {eid:(math.cos(2*math.pi*i/len(ids)), math.sin(2*math.pi*i/len(ids))) for i,eid in enumerate(order)}
        crossings = sum(_crosses(points[a],points[b],points[c],points[d])
                        for i,(a,b) in enumerate(pairs) for c,d in pairs[i+1:] if len({a,b,c,d})==4)
        # Preserve source order among equally good layouts for stable pictures.
        key = crossings, tuple(ids.index(eid) for eid in order)
        if best is None or key < best[0]:
            best = key, order
    return best[1]


def _two_entity_layout(diagram):
    relation = diagram.relationships[0]
    attr_width = max([112] + [_text_width(a.name)+46 for e in diagram.entities for a in e.attributes])
    relation_attr_width = max([112] + [_text_width(a.name)+46 for a in relation.attributes])
    columns = min(3, (max(len(e.attributes) for e in diagram.entities)+1)//2)
    half_cluster = (columns-1)/2*(attr_width+42)+attr_width/2
    relation_extent = max(_relationship(relation,0,0).w/2,
        (len(relation.attributes)-1)/2*(relation_attr_width+44)+relation_attr_width/2)
    center_distance = half_cluster + max(270, relation_extent) + 145
    nodes, edges = [], []
    for side, entity in zip((-1,1), diagram.entities):
        x = side*center_distance
        nodes.append(_entity(entity,x,0))
        count = len(entity.attributes)
        top = (count+1)//2
        for start, amount, y in ((0,top,-190),(top,count-top,190)):
            for column in range(amount):
                index = start+column
                ax=x+(column-(amount-1)/2)*(attr_width+42)
                attr=_attribute(entity.id,index,entity.attributes[index],ax,y)
                nodes.append(attr); edges.append((entity.id,attr.id,None))
    nodes.append(_relationship(relation,0,0))
    for participant in relation.participants:
        edges.append((participant.entity,relation.id,participant.cardinality))
    for index, attribute in enumerate(relation.attributes):
        ax=(index-(len(relation.attributes)-1)/2)*(relation_attr_width+44)
        attr=_attribute(relation.id,index,attribute,ax,245)
        nodes.append(attr); edges.append((relation.id,attr.id,None))
    return nodes, edges


def _segment_hits_node(a, b, node, margin=12):
    # Conservative open AABB intersection, used only to choose free attribute space.
    left,right=node.x-node.w/2-margin,node.x+node.w/2+margin
    top,bottom=node.y-node.h/2-margin,node.y+node.h/2+margin
    tmin,tmax=0.,1.
    for origin,delta,low,high in ((a[0],b[0]-a[0],left,right),(a[1],b[1]-a[1],top,bottom)):
        if abs(delta)<1e-9:
            if origin<low or origin>high:return False
        else:
            p,q=(low-origin)/delta,(high-origin)/delta
            tmin=max(tmin,min(p,q));tmax=min(tmax,max(p,q))
            if tmin>tmax:return False
    return tmax>0.001 and tmin<0.999


def _radial_layout(diagram):
    by_id={e.id:e for e in diagram.entities}
    order=_circle_order(diagram)
    # Keep all entity attributes outside the polygon, and relationship lines inside.
    radius=810
    points={eid:(radius*math.cos(-math.pi/2+2*math.pi*i/len(order)),
                 radius*math.sin(-math.pi/2+2*math.pi*i/len(order))) for i,eid in enumerate(order)}
    nodes=[_entity(by_id[eid],*points[eid]) for eid in order]
    edges=[]
    for eid in order:
        entity=by_id[eid];x,y=points[eid]
        outward=math.atan2(y,x)
        widths=[max(112,_text_width(a.name)+46) for a in entity.attributes]
        distance=max(325,(max(widths)+22)*2.25 if len(widths)>3 else (max(widths)+22)*1.35)
        angles=[0] if len(widths)==1 else [-70+140*i/(len(widths)-1) for i in range(len(widths))]
        for index,(attribute,angle) in enumerate(zip(entity.attributes,angles)):
            direction=outward+math.radians(angle)
            attr=_attribute(eid,index,attribute,x+distance*math.cos(direction),y+distance*math.sin(direction))
            nodes.append(attr);edges.append((eid,attr.id,None))
    relation_nodes=[]
    for relation in diagram.relationships:
        a,b=[points[p.entity] for p in relation.participants]
        rel=_relationship(relation,(a[0]+b[0])/2,(a[1]+b[1])/2)
        relation_nodes.append(rel)
        for participant in relation.participants:
            edges.append((participant.entity,relation.id,participant.cardinality))
    nodes.extend(relation_nodes)
    immutable_edges=[(points[p.entity],(rel.x,rel.y),rel.id)
                     for relation,rel in zip(diagram.relationships,relation_nodes) for p in relation.participants]
    for relation,rel in zip(diagram.relationships,relation_nodes):
        if not relation.attributes:continue
        a,b=[points[p.entity] for p in relation.participants]
        length=math.hypot(b[0]-a[0],b[1]-a[1])
        tangent=((b[0]-a[0])/length,(b[1]-a[1])/length)
        normal=(-tangent[1],tangent[0])
        if normal[0]*rel.x+normal[1]*rel.y>0:normal=(-normal[0],-normal[1])
        width=max(max(112,_text_width(attr.name)+46) for attr in relation.attributes)
        selected=None
        # Prefer inward space; alternate sides/distances if another relationship
        # or an existing attribute occupies the first candidate positions.
        for distance in (225,340,465,590,740):
            for sign in (1,-1):
                proposed=[]
                for index,attribute in enumerate(relation.attributes):
                    shift=(index-(len(relation.attributes)-1)/2)*(width+52)
                    proposed.append(_attribute(relation.id,index,attribute,
                        rel.x+normal[0]*distance*sign+tangent[0]*shift,
                        rel.y+normal[1]*distance*sign+tangent[1]*shift))
                if any(_overlaps(attr,existing) for attr in proposed for existing in nodes):continue
                if any(_overlaps(attr,other) for i,attr in enumerate(proposed) for other in proposed[i+1:]):continue
                if any(_segment_hits_node(start,end,attr) for attr in proposed for start,end,owner in immutable_edges):continue
                if any(_segment_hits_node((rel.x,rel.y),(attr.x,attr.y),existing)
                       for attr in proposed for existing in nodes if existing.id!=rel.id):continue
                selected=proposed;break
            if selected is not None:break
        if selected is None:
            raise ValueError('该示例的联系属性过密，请减少实体或联系属性后重新生成')
        nodes.extend(selected)
        edges.extend((relation.id,attr.id,None) for attr in selected)
    return nodes,edges


def diagram_layout(diagram):
    """Return geometry useful to both rendering and regression checks."""
    diagram=ChenDiagram.model_validate(diagram)
    nodes,edges=(_two_entity_layout(diagram) if len(diagram.entities)==2 else _radial_layout(diagram))
    if any(_overlaps(a,b,8) for i,a in enumerate(nodes) for b in nodes[i+1:]):
        raise ValueError('该示例图形过密，请缩短属性名或简化示例后重新生成')
    return nodes,edges


def render_svg(diagram):
    diagram=ChenDiagram.model_validate(diagram)
    nodes,edges=diagram_layout(diagram)
    by_id={n.id:n for n in nodes}
    minx=min(n.x-n.w/2 for n in nodes)-60
    maxx=max(n.x+n.w/2 for n in nodes)+60
    miny=min(n.y-n.h/2 for n in nodes)-100
    maxy=max(n.y+n.h/2 for n in nodes)+105
    title_width=_text_width(diagram.title,25)+100
    if title_width>maxx-minx:
        middle=(minx+maxx)/2;minx=middle-title_width/2;maxx=middle+title_width/2
    width,height=math.ceil(maxx-minx),math.ceil(maxy-miny)
    def f(value):return f'{value:.2f}'.rstrip('0').rstrip('.')
    svg=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="{f(minx)} {f(miny)} {width} {height}" role="img" aria-labelledby="chen-title chen-description">',
         f'<title id="chen-title">{escape(diagram.title)}</title>',
         '<desc id="chen-description">陈氏 ER 图：矩形为实体，菱形为联系，椭圆为属性；标识属性文字加下划线。所有图形边框和连接均为单线；1、M、N 表示联系基数。</desc>',
         f'<rect class="chen-background" x="{f(minx)}" y="{f(miny)}" width="{width}" height="{height}" fill="#ffffff"/>',
         '<g stroke="#172126" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round">']
    labels=[]
    for source,target,cardinality in edges:
        a,b=by_id[source],by_id[target]
        start,end=a.boundary((b.x,b.y)),b.boundary((a.x,a.y))
        svg.append(f'<line class="chen-connector" data-source="{escape(source,quote=True)}" data-target="{escape(target,quote=True)}" x1="{f(start[0])}" y1="{f(start[1])}" x2="{f(end[0])}" y2="{f(end[1])}"/>')
        if cardinality:
            dx,dy=end[0]-start[0],end[1]-start[1];length=math.hypot(dx,dy)
            advance=min(72,length*.32)
            labels.append((start[0]+dx/length*advance+dy/length*20,
                           start[1]+dy/length*advance-dx/length*20,cardinality))
    svg.append('</g><g stroke="#172126" stroke-width="2" fill="#ffffff">')
    for node in nodes:
        attrs=f'class="chen-{node.kind}" data-node="{escape(node.id,quote=True)}"'
        if node.kind=='entity':
            svg.append(f'<rect {attrs} x="{f(node.x-node.w/2)}" y="{f(node.y-node.h/2)}" width="{f(node.w)}" height="{f(node.h)}"/>')
        elif node.kind=='relationship':
            points=f'{f(node.x)},{f(node.y-node.h/2)} {f(node.x+node.w/2)},{f(node.y)} {f(node.x)},{f(node.y+node.h/2)} {f(node.x-node.w/2)},{f(node.y)}'
            svg.append(f'<polygon {attrs} points="{points}"/>')
        else:
            svg.append(f'<ellipse {attrs} cx="{f(node.x)}" cy="{f(node.y)}" rx="{f(node.w/2)}" ry="{f(node.h/2)}"/>')
    svg.append('</g><g fill="#172126" font-family="Microsoft YaHei, Noto Sans CJK SC, PingFang SC, sans-serif" font-size="20" text-anchor="middle">')
    for node in nodes:
        underline=' text-decoration="underline"' if node.key else ''
        svg.append(f'<text x="{f(node.x)}" y="{f(node.y+7)}"{underline}>{escape(node.label)}</text>')
    for x,y,label in labels:
        svg.append(f'<text class="chen-cardinality" x="{f(x)}" y="{f(y)}" font-weight="600">{label}</text>')
    svg.append(f'<text x="{f((minx+maxx)/2)}" y="{f(miny+44)}" font-size="25" font-weight="600">{escape(diagram.title)}</text>')
    svg.append(f'<text x="{f((minx+maxx)/2)}" y="{f(maxy-28)}" font-size="17">矩形：实体　菱形：联系　椭圆：属性　下划线：标识属性　1 / M / N：基数</text>')
    svg.append('</g></svg>')
    return ''.join(svg)


def diagram_from_trace(trace):
    if not isinstance(trace,list):return None
    for record in reversed(trace):
        if not isinstance(record,dict) or record.get('tool')!='chen_diagram':continue
        try:
            diagram=ChenDiagram.model_validate(record.get('diagram'))
            diagram_layout(diagram)
            return diagram
        except (ValueError,TypeError):
            return None
    return None


def diagram_descriptor(message):
    if message.role!='assistant' or message.status!='success' or not isinstance(message.id,int) or message.id<1:
        return None
    diagram=diagram_from_trace(message.tool_trace)
    if diagram is None:return None
    url=f'/api/v1/messages/{message.id}/diagram.svg'
    return {'kind':'chen_er','title':diagram.title,'svg_url':url,'download_url':url+'?download=true'}
