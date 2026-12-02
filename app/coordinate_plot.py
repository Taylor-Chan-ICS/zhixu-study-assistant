"""Validated coordinate diagrams rendered as original SVG images."""
from math import ceil, floor, log10
from typing import Literal
from unicodedata import east_asian_width
from xml.etree.ElementTree import Element, SubElement, tostring

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class PlotInput(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)


def _label(value):
    if value is not None and any(
        ord(char) < 32 or ord(char) == 127
        or 0xD800 <= ord(char) <= 0xDFFF or ord(char) in (0xFFFE, 0xFFFF)
        for char in value
    ):
        raise ValueError('图中文字不能包含控制字符或换行')
    return value


class Coordinate(PlotInput):
    x: float = Field(strict=True, allow_inf_nan=False, ge=-1e9, le=1e9)
    y: float = Field(strict=True, allow_inf_nan=False, ge=-1e9, le=1e9)


class PlotCurve(PlotInput):
    label: str = Field(min_length=1, max_length=40)
    points: list[Coordinate] = Field(min_length=2, max_length=32)
    dashed: bool = Field(default=False, strict=True)

    _labels = field_validator('label')(_label)

    @model_validator(mode='after')
    def distinct_coordinates(self):
        if all(point.x == self.points[0].x and point.y == self.points[0].y for point in self.points):
            raise ValueError('每条曲线至少需要两个不同的坐标')
        return self


class PlotPoint(Coordinate):
    label: str = Field(min_length=1, max_length=32)
    guides: bool = Field(default=False, strict=True)
    x_guide_label: str | None = Field(default=None, min_length=1, max_length=16)
    y_guide_label: str | None = Field(default=None, min_length=1, max_length=16)

    _labels = field_validator('label', 'x_guide_label', 'y_guide_label')(_label)


class CoordinateDiagram(PlotInput):
    kind: Literal['economics', 'coordinate_plot']
    title: str = Field(min_length=1, max_length=90)
    x_label: str = Field(min_length=1, max_length=50)
    y_label: str = Field(min_length=1, max_length=50)
    curves: list[PlotCurve] = Field(max_length=8)
    points: list[PlotPoint] = Field(default_factory=list, max_length=8)

    _labels = field_validator('title', 'x_label', 'y_label')(_label)

    @model_validator(mode='after')
    def has_data(self):
        if not self.curves and not self.points:
            raise ValueError('坐标图至少需要一条曲线或一个点')
        return self


WIDTH, HEIGHT = 760, 500
LEFT, RIGHT, TOP, BOTTOM = 114, 646, 111, 408
INK = '#243746'
GUIDE = '#617887'
COLORS = ('#1e5c85', '#a14b32', '#507449', '#764d87', '#9b6b20', '#16756e', '#94627d', '#526088')


def _element(parent, tag, **attrs):
    return SubElement(parent, tag, {
        prop.replace('_', '-'): f'{value:.3f}' if isinstance(value, float) else str(value)
        for prop, value in attrs.items()
    })


def _line(parent, x1, y1, x2, y2, **attrs):
    return _element(parent, 'line', x1=x1, y1=y1, x2=x2, y2=y2, **attrs)


def _text(parent, label, x, y, *, size=16, max_width=210, **attrs):
    estimated = sum(1 if east_asian_width(char) in {'F', 'W'} else 0.6 for char in label) * size
    if estimated > max_width:
        attrs.update(textLength=max_width, lengthAdjust='spacingAndGlyphs')
    node = _element(parent, 'text', x=x, y=y, font_size=size, **attrs)
    node.text = label


def _extent(values, include_origin):
    low, high = min(values), max(values)
    if include_origin:
        low, high = min(0, low), max(0, high)
    if low == high:
        extra = max(abs(low) * 0.08, 1e-12)
        return (0, 1) if low == 0 else (low - extra, low + extra)
    extra = (high - low) * 0.08
    return (0 if low == 0 else low - extra), (0 if high == 0 else high + extra)


def _tick_values(low, high):
    target = (high - low) / 5
    if target <= 0:
        return []
    unit = 10 ** floor(log10(target))
    if not unit:
        return []
    step = next(unit * n for n in (1, 2, 5, 10) if unit * n >= target)
    return [i * step for i in range(ceil(low / step), floor(high / step) + 1) if i]


def _curve_label(parent, label, coordinates, color):
    first, last = coordinates[0], coordinates[-1]
    if abs(first[0] - last[0]) < 8:
        x, y = min((first, last), key=lambda p: p[1])
        _text(parent, label, x, y - 15, fill=color, text_anchor='middle')
    else:
        x, y = max((first, last), key=lambda p: p[0])
        _text(parent, label, x - 5, y - 13, fill=color, text_anchor='end')


def render_svg(diagram: CoordinateDiagram) -> str:
    coords = [point for curve in diagram.curves for point in curve.points] + diagram.points
    include_origin = diagram.kind == 'economics'
    x_low, x_high = _extent([point.x for point in coords], include_origin)
    y_low, y_high = _extent([point.y for point in coords], include_origin)

    def project(x, y):
        return (
            LEFT + (x - x_low) / (x_high - x_low) * (RIGHT - LEFT),
            BOTTOM - (y - y_low) / (y_high - y_low) * (BOTTOM - TOP),
        )

    root = Element('svg', {
        'xmlns': 'http://www.w3.org/2000/svg', 'width': str(WIDTH), 'height': str(HEIGHT),
        'viewBox': f'0 0 {WIDTH} {HEIGHT}', 'role': 'img', 'aria-labelledby': 'title',
        'font-family': 'Inter, Microsoft YaHei, PingFang SC, Noto Sans CJK SC, sans-serif',
    })
    _element(root, 'title', id='title').text = diagram.title
    _element(root, 'rect', width=WIDTH, height=HEIGHT, fill='white')
    _text(root, diagram.title, WIDTH / 2, 48, size=25, max_width=WIDTH - 64,
          text_anchor='middle', fill=INK, font_weight=600)

    axis_x, axis_y = project(0 if x_low <= 0 <= x_high else x_low,
                             0 if y_low <= 0 <= y_high else y_low)
    guides = _element(root, 'g', stroke=GUIDE, stroke_width=1.4, stroke_dasharray='5 5')
    for point in diagram.points:
        if point.guides:
            x, y = project(point.x, point.y)
            _line(guides, x, y, x, axis_y)
            _line(guides, x, y, axis_x, y)

    axes = _element(root, 'g', stroke=INK, stroke_width=1.8)
    _line(axes, LEFT - 10, axis_y, RIGHT + 12, axis_y)
    _line(axes, axis_x, BOTTOM + 10, axis_x, TOP - 12)
    _element(axes, 'path', d=f'M{RIGHT+5} {axis_y-5}L{RIGHT+13} {axis_y}l-8 5Z', fill=INK)
    _element(axes, 'path', d=f'M{axis_x-5} {TOP-5}L{axis_x} {TOP-13}l5 8Z', fill=INK)
    if diagram.kind == 'coordinate_plot':
        for value in _tick_values(x_low, x_high):
            x, _ = project(value, y_low)
            _line(axes, x, axis_y, x, axis_y + 5)
            _text(root, f'{value:.4g}', x, axis_y + 18, size=12, text_anchor='middle', fill=GUIDE)
        for value in _tick_values(y_low, y_high):
            _, y = project(x_low, value)
            _line(axes, axis_x - 5, y, axis_x, y)
            _text(root, f'{value:.4g}', axis_x - 9, y + 4, size=12, text_anchor='end', fill=GUIDE)
    _text(root, diagram.y_label, axis_x, TOP - 30, max_width=190,
          text_anchor='middle', fill=INK, font_weight=500)
    _text(root, diagram.x_label, RIGHT + 28, min(axis_y + 43, HEIGHT - 21), max_width=220,
          text_anchor='end', fill=INK, font_weight=500)

    curve_paths = _element(root, 'g', fill='none', stroke_width=3.4,
                           stroke_linejoin='round', stroke_linecap='round')
    curve_labels = _element(root, 'g', font_weight=600, stroke='white', stroke_width=5,
                            paint_order='stroke fill', stroke_linejoin='round')
    for index, curve in enumerate(diagram.curves):
        color = COLORS[index]
        coordinates = [project(p.x, p.y) for p in curve.points]
        path = ' '.join(f'{x:.3f},{y:.3f}' for x, y in coordinates)
        dashed = {'stroke_dasharray': '9 6'} if curve.dashed else {}
        _element(curve_paths, 'polyline', points=path, stroke=color, **dashed)
        _curve_label(curve_labels, curve.label, coordinates, color)

    points = _element(root, 'g', fill=INK, font_weight=600)
    for point in diagram.points:
        x, y = project(point.x, point.y)
        _element(points, 'circle', cx=x, cy=y, r=5.5, stroke='white', stroke_width=1.4)
        _text(points, point.label, x + 11, y - 10,
              stroke='white', stroke_width=4, paint_order='stroke fill')
        if point.guides:
            if point.x_guide_label:
                _text(points, point.x_guide_label, x, axis_y + 26, text_anchor='middle')
            if point.y_guide_label:
                _text(points, point.y_guide_label, axis_x - 12, y + 5, text_anchor='end')
    return tostring(root, encoding='unicode')


def mundell_fleming_diagram() -> CoordinateDiagram:
    """Schematic small-open-economy equilibrium in output/exchange-rate space."""
    return CoordinateDiagram(
        kind='economics', title='蒙代尔–弗莱明模型',
        x_label='产出 Y', y_label='名义汇率 e',
        curves=[
            PlotCurve(label='IS*  产品市场均衡', points=[Coordinate(x=1, y=8), Coordinate(x=9, y=2)]),
            PlotCurve(label='LM*  货币市场均衡', points=[Coordinate(x=5, y=1), Coordinate(x=5, y=9)]),
        ],
        points=[PlotPoint(label='E₀', x=5, y=5, guides=True, x_guide_label='Y₀', y_guide_label='e₀')],
    )
