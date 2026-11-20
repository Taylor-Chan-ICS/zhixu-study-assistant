"""Standard Chen symbols, bounded data and escaped diagram output."""
from copy import deepcopy
from types import SimpleNamespace
from xml.etree import ElementTree as ET

import pytest
from pydantic import ValidationError

from app.chen import (ChenDiagram, diagram_descriptor, diagram_from_trace,
                      diagram_layout, render_svg, _overlaps, _segment_hits_node)


NS = {'s': 'http://www.w3.org/2000/svg'}


def example(count=2):
    entities = [
        {'id': 'student', 'name': '学生', 'attributes': [{'name': '学号', 'key': True}, {'name': '姓名'}]},
        {'id': 'course', 'name': '课程', 'attributes': [{'name': '课程号', 'key': True}, {'name': '课程名'}]},
        {'id': 'teacher', 'name': '教师', 'attributes': [{'name': '工号', 'key': True}, {'name': '姓名'}]},
        {'id': 'department', 'name': '院系', 'attributes': [{'name': '系号', 'key': True}, {'name': '系名'}]},
    ][:count]
    relationships = [{'id': 'enroll', 'name': '选修', 'participants': [{'entity': 'student', 'cardinality': 'M'}, {'entity': 'course', 'cardinality': 'N'}], 'attributes': [{'name': '成绩'}]}]
    if count >= 3:
        relationships.append({'id': 'teach', 'name': '讲授', 'participants': [{'entity': 'teacher', 'cardinality': '1'}, {'entity': 'course', 'cardinality': 'N'}]})
    if count >= 4:
        relationships.append({'id': 'belong', 'name': '隶属', 'participants': [{'entity': 'teacher', 'cardinality': 'N'}, {'entity': 'department', 'cardinality': '1'}]})
    return {'kind': 'chen_er', 'title': '学生选课示例', 'entities': entities, 'relationships': relationships}


def xml(value):
    return ET.fromstring(render_svg(value))


@pytest.mark.parametrize('count', [2, 3, 4])
def test_chen_symbols_have_one_outline_and_one_edge_per_connection(count):
    data = example(count)
    root = xml(data)
    assert len(root.findall('.//s:rect[@class="chen-entity"]', NS)) == count
    assert len(root.findall('.//s:polygon[@class="chen-relationship"]', NS)) == count - 1
    assert len(root.findall('.//s:ellipse[@class="chen-attribute"]', NS)) == count * 2 + 1
    lines = root.findall('.//s:line', NS)
    assert len(lines) == count * 2 + 1 + (count - 1) * 2
    connections = [(e.attrib['data-source'], e.attrib['data-target']) for e in lines]
    assert len(set(connections)) == len(connections)
    assert len(root.findall('.//s:text[@text-decoration="underline"]', NS)) == count
    assert len(root.findall('.//s:text[@class="chen-cardinality"]', NS)) == (count - 1) * 2
    assert root.findall('.//s:marker', NS) == []
    assert root.findall('.//s:path', NS) == []
    assert root.findall('.//s:filter', NS) == []


@pytest.mark.parametrize('count', [2, 3, 4])
def test_layout_is_deterministic_has_no_overlapping_shapes_and_stays_inside_viewbox(count):
    data = example(count)
    first = render_svg(data)
    assert render_svg(data) == first
    root = ET.fromstring(first)
    left, top, width, height = map(float, root.attrib['viewBox'].split())
    nodes, edges = diagram_layout(data)
    assert not any(_overlaps(a, b, 0) for index, a in enumerate(nodes) for b in nodes[index+1:])
    for node in nodes:
        assert left <= node.x - node.w / 2 < node.x + node.w / 2 <= left + width
        assert top <= node.y - node.h / 2 < node.y + node.h / 2 <= top + height
    by_id = {n.id: n for n in nodes}
    for source, target, _ in edges:
        a, b = by_id[source], by_id[target]
        start, end = a.boundary((b.x, b.y)), b.boundary((a.x, a.y))
        assert not any(_segment_hits_node(start, end, node, 0) for node in nodes if node.id not in (source, target))


def test_text_is_escaped_as_data_and_cannot_create_svg_markup():
    data = example()
    data['title'] = '<script>alert(1)</script>&'
    data['entities'][0]['name'] = '<image href="x"/>'
    data['entities'][0]['attributes'][0]['name'] = '<svg onload="x">'
    content = render_svg(data)
    root = ET.fromstring(content)
    assert root.find('s:title', NS).text == data['title']
    assert data['entities'][0]['name'] in [t.text for t in root.findall('.//s:text', NS)]
    assert root.findall('.//s:script', NS) == root.findall('.//s:image', NS) == []
    assert all(not name.startswith('on') and name != 'href' for node in root.iter() for name in node.attrib)


@pytest.mark.parametrize('mutation', [
    lambda d: d['entities'][0].update(id='../unsafe'),
    lambda d: d['entities'][0].update(url='https://outside.example/image.svg'),
    lambda d: d['entities'][0].update(x=30),
    lambda d: d['entities'][0]['attributes'][0].update(name='bad\nname'),
    lambda d: d['entities'][0]['attributes'][0].update(key='true'),
    lambda d: d['entities'][0].update(attributes=[{'name': '姓名'}]),
    lambda d: d['entities'][0]['attributes'].append({'name': '姓名'}),
    lambda d: d['relationships'][0]['participants'][0].update(entity='unknown'),
    lambda d: d['relationships'][0]['participants'][0].update(entity='course'),
    lambda d: d['relationships'][0]['participants'][0].update(cardinality='0..*'),
    lambda d: d['relationships'][0].update(id='student'),
    lambda d: d['relationships'][0]['attributes'][0].update(key=True),
    lambda d: d['relationships'].append({**deepcopy(d['relationships'][0]), 'id': 'enroll_again'}),
    lambda d: d['entities'].append({'id': 'alone', 'name': '孤立实体', 'attributes': [{'name': '编号', 'key': True}]}),
])
def test_invalid_graph_and_untrusted_markup_controls_are_rejected(mutation):
    data = example()
    mutation(data)
    with pytest.raises(ValidationError):
        ChenDiagram.model_validate(data)


def test_schema_limits_bound_output_and_labels():
    data = example()
    data['entities'][0]['attributes'] = [{'name': f'属性{i}', 'key': i == 0} for i in range(7)]
    with pytest.raises(ValidationError):
        ChenDiagram.model_validate(data)
    data = example()
    data['entities'][0]['name'] = '超' * 21
    with pytest.raises(ValidationError):
        ChenDiagram.model_validate(data)
    data = example()
    data['relationships'][0]['participants'][0]['cardinality'] = 'm'
    assert ChenDiagram.model_validate(data).relationships[0].participants[0].cardinality == 'M'


def test_dense_two_entity_example_has_readable_separate_attributes():
    data = example()
    for entity in data['entities']:
        entity['attributes'] = [{'name': f'属性{i}的较长名称', 'key': i == 0} for i in range(6)]
    data['relationships'][0]['attributes'] = [{'name': '成绩'}, {'name': '学期'}, {'name': '选课日期'}]
    root = xml(data)
    assert len(root.findall('.//s:ellipse', NS)) == 15
    nodes, _ = diagram_layout(data)
    assert not any(_overlaps(a, b, 0) for index, a in enumerate(nodes) for b in nodes[index+1:])


def test_four_entity_cycle_has_no_crossing_core_connections():
    data = example(4)
    data['relationships'].append({'id': 'study_at', 'name': '就读', 'participants': [{'entity': 'student', 'cardinality': 'N'}, {'entity': 'department', 'cardinality': '1'}]})
    assert len(xml(data).findall('.//s:polygon', NS)) == 4
    nodes, _ = diagram_layout(data)
    assert not any(_overlaps(a, b, 0) for index, a in enumerate(nodes) for b in nodes[index+1:])


def test_descriptor_only_exposes_owned_route_for_valid_saved_assistant_diagram():
    trace = [{'tool': 'other'}, {'tool': 'chen_diagram', 'diagram': example()}]
    m = SimpleNamespace(id=42, role='assistant', status='success', tool_trace=trace)
    assert diagram_from_trace(trace).title == '学生选课示例'
    assert diagram_descriptor(m) == {'kind': 'chen_er', 'title': '学生选课示例', 'svg_url': '/api/v1/messages/42/diagram.svg', 'download_url': '/api/v1/messages/42/diagram.svg?download=true'}
    for field, value in [('role', 'user'), ('status', 'pending'), ('id', -1)]:
        copy = SimpleNamespace(**vars(m));setattr(copy, field, value)
        assert diagram_descriptor(copy) is None
    assert diagram_from_trace([{'tool': 'chen_diagram', 'diagram': '<svg/>'}]) is None
    assert diagram_from_trace(None) is None
