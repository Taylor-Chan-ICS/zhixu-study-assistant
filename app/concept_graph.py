"""Small relationship diagrams and flowcharts rendered as SVG."""

from collections import Counter
from math import atan2, cos, hypot, pi, sin
from typing import Annotated, Literal
from unicodedata import east_asian_width
from xml.etree.ElementTree import Element, SubElement, tostring

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class GraphInput(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)


NodeId = Annotated[str, Field(pattern=r'^[A-Za-z][A-Za-z0-9_-]{0,23}$')]


def _valid_text(value):
    if value is not None and any(
        ord(char) < 32 or ord(char) == 127
        or 0xD800 <= ord(char) <= 0xDFFF or ord(char) in (0xFFFE, 0xFFFF)
        for char in value
    ):
        raise ValueError('图中文字不能包含控制字符或换行')
    return value


class GraphNode(GraphInput):
    id: NodeId
    label: str = Field(min_length=1, max_length=44)

    _label = field_validator('label')(_valid_text)


class GraphEdge(GraphInput):
    source: NodeId
    target: NodeId
    label: str | None = Field(default=None, min_length=1, max_length=30)

    _label = field_validator('label')(_valid_text)


class ConceptGraph(GraphInput):
    kind: Literal['concept_graph']
    title: str = Field(min_length=1, max_length=90)
    nodes: list[GraphNode] = Field(min_length=2, max_length=12)
    edges: list[GraphEdge] = Field(max_length=20)
    directed: bool = Field(default=True, strict=True)

    _title = field_validator('title')(_valid_text)

    @model_validator(mode='after')
    def validate_connections(self):
        ids = {node.id for node in self.nodes}
        if len(ids) != len(self.nodes):
            raise ValueError('节点 ID 必须唯一')
        seen = set()
        for edge in self.edges:
            if edge.source not in ids or edge.target not in ids or edge.source == edge.target:
                raise ValueError('连线须连接两个不同的已有节点')
            pair = (edge.source, edge.target) if self.directed else tuple(sorted((edge.source, edge.target)))
            if pair in seen:
                raise ValueError('同向节点之间最多一条连线')
            seen.add(pair)
        return self


BOX_W, BOX_H = 180, 74
INK, STROKE, FILL = '#243746', '#567080', '#f2f7fa'


def _units(text):
    return sum(1 if east_asian_width(char) in {'F', 'W'} else 0.62 for char in text)


def _wrap(text, limit):
    lines, current = [], ''
    for char in text:
        if current and _units(current + char) > limit:
            head, space, tail = current.rpartition(' ')
            if not space or not head:
                head, tail = current, ''
            lines.append(head)
            current = tail
        current += char
    return lines + [current]


def _directed_positions(graph):
    remaining = [node.id for node in graph.nodes]
    predecessors = {key: set() for key in remaining}
    for edge in graph.edges:
        predecessors[edge.target].add(edge.source)
    ranks = []
    while remaining:
        members = set(remaining)
        # Breaking a cycle at one node leaves the back edge for the outside gutter.
        ready = [key for key in remaining if not predecessors[key] & members] or remaining[:1]
        ranks.append(ready)
        remaining = [key for key in remaining if key not in ready]
    width = max(700, max(map(len, ranks)) * 225 + 380)
    positions = {}
    rank_of = {}
    for row, keys in enumerate(ranks):
        for col, key in enumerate(keys):
            positions[key] = (width / 2 + (col - (len(keys) - 1) / 2) * 225, 157 + row * 155)
            rank_of[key] = row
    return positions, rank_of, width, 234 + (len(ranks) - 1) * 155


def _undirected_positions(graph):
    neighbors = Counter(key for edge in graph.edges for key in (edge.source, edge.target))
    center = max(graph.nodes, key=lambda node: neighbors[node.id])
    other = [node.id for node in graph.nodes if node.id != center.id]
    if len(other) == 1:
        return {center.id: (205, 155), other[0]: (515, 155)}, 720, 245
    radius = max(212, len(other) * 38)
    width, height = 2 * radius + 260, 2 * radius + 224
    cx, cy = width / 2, height / 2 + 27
    positions = {center.id: (cx, cy)}
    for index, key in enumerate(other):
        angle = index * 2 * pi / len(other) - pi / 2
        positions[key] = (cx + radius * cos(angle), cy + radius * sin(angle))
    return positions, width, height


def _box_contact(source, target):
    x, y = source
    angle = atan2(target[1] - y, target[0] - x)
    dx, dy = cos(angle), sin(angle)
    scale = 1 / max(abs(dx) / (BOX_W / 2), abs(dy) / (BOX_H / 2))
    return x + dx * scale, y + dy * scale


def _edge_path(source, target, width, rails, use_gutter):
    if not use_gutter:
        return [_box_contact(source, target), _box_contact(target, source)]
    on_left = (source[0] + target[0]) / 2 <= width / 2
    lane = 65 + rails[on_left] * 16
    rails[on_left] = (rails[on_left] + 1) % 6
    x = lane if on_left else width - lane
    ax, ay = source
    bx, by = target
    return [(ax, ay + BOX_H / 2), (ax, ay + 62), (x, ay + 62),
            (x, by - 62), (bx, by - 62), (bx, by - BOX_H / 2)]


def _element(parent, tag, **attrs):
    return SubElement(parent, tag, {key.replace('_', '-'): str(value) for key, value in attrs.items()})


def _text(parent, lines, x, y, font_size, color, weight):
    text = _element(parent, 'text', x=f'{x:.2f}', y=f'{y - (len(lines) - 1) * font_size * 0.58:.2f}',
                    fill=color, font_size=font_size, font_weight=weight, text_anchor='middle',
                    dominant_baseline='central')
    for index, line in enumerate(lines):
        _element(text, 'tspan', x=f'{x:.2f}', dy=0 if not index else f'{font_size*1.16:.2f}').text = line


def _edge_label(parent, label, path, occupied, width, height):
    lines = _wrap(label, 12)
    box_w = 14 * max(map(_units, lines)) + 11
    box_h = 16 * len(lines) + 5
    a, b = max(zip(path, path[1:]), key=lambda pair: hypot(pair[1][0] - pair[0][0], pair[1][1] - pair[0][1]))
    for bias in (0.5, 0.37, 0.63, 0.27, 0.73):
        x, y = (a[0] + (b[0] - a[0]) * bias, a[1] + (b[1] - a[1]) * bias)
        x = max(box_w / 2 + 8, min(width - box_w / 2 - 8, x))
        y = max(box_h / 2 + 85, min(height - box_h / 2 - 8, y))
        if all(abs(x - ox) >= (box_w + ow) / 2 + 4 or abs(y - oy) >= (box_h + oh) / 2 + 4
               for ox, oy, ow, oh in occupied):
            break
    occupied.append((x, y, box_w, box_h))
    _element(parent, 'rect', x=f'{x-box_w/2:.2f}', y=f'{y-box_h/2:.2f}', width=f'{box_w:.2f}',
             height=box_h, rx=4, fill='white')
    _text(parent, lines, x, y, 14, INK, 500)


def render_svg(graph: ConceptGraph) -> str:
    if graph.directed:
        positions, ranks, width, height = _directed_positions(graph)
    else:
        positions, width, height = _undirected_positions(graph)
        ranks = {}
    root = Element('svg', {'xmlns': 'http://www.w3.org/2000/svg', 'width': str(width),
                           'height': str(height), 'viewBox': f'0 0 {width} {height}', 'role': 'img',
                           'aria-labelledby': 'graph-title',
                           'font-family': 'Inter, Microsoft YaHei, PingFang SC, Noto Sans CJK SC, sans-serif'})
    _element(root, 'title', id='graph-title').text = graph.title
    _element(root, 'rect', width=width, height=height, fill='white')
    _text(root, _wrap(graph.title, min(42, (width - 54) / 20)), width / 2, 48, 20, INK, 650)
    if graph.directed:
        marker = _element(_element(root, 'defs'), 'marker', id='graph-arrow', markerWidth=9,
                          markerHeight=9, refX=8, refY=4.5, orient='auto')
        _element(marker, 'path', d='M0 0 L8 4.5 L0 9 Z', fill=STROKE)

    lines = _element(root, 'g', stroke=STROKE, fill='none', stroke_width=1.8, stroke_linejoin='round')
    labels = _element(root, 'g')
    occupied = [(x, y, BOX_W, BOX_H) for x, y in positions.values()]
    rails = {True: 0, False: 0}
    for edge in graph.edges:
        source, target = positions[edge.source], positions[edge.target]
        path = _edge_path(source, target, width, rails,
                          graph.directed and ranks[edge.target] - ranks[edge.source] != 1)
        attrs = {'marker_end': 'url(#graph-arrow)'} if graph.directed else {}
        _element(lines, 'polyline', points=' '.join(f'{x:.2f},{y:.2f}' for x, y in path), **attrs)
        if edge.label:
            _edge_label(labels, edge.label, path, occupied, width, height)

    nodes = _element(root, 'g')
    for node in graph.nodes:
        x, y = positions[node.id]
        _element(nodes, 'rect', x=f'{x - BOX_W/2:.2f}', y=f'{y - BOX_H/2:.2f}', width=BOX_W,
                 height=BOX_H, rx=10, fill=FILL, stroke=STROKE, stroke_width=1.5)
        _text(nodes, _wrap(node.label, 11), x, y, 15, INK, 600)
    return tostring(root, encoding='unicode')
