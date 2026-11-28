from xml.etree.ElementTree import fromstring

import pytest
from pydantic import ValidationError

from app.concept_graph import ConceptGraph, render_svg


NS = {'svg': 'http://www.w3.org/2000/svg'}


def payload():
    return {
        'kind': 'concept_graph', 'title': '反馈控制流程',
        'nodes': [{'id': 'sense', 'label': '采集数据'}, {'id': 'control', 'label': '计算控制量'},
                  {'id': 'apply', 'label': '执行并观测'}, {'id': 'review', 'label': '人工校验'}],
        'edges': [{'source': 'sense', 'target': 'control'}, {'source': 'control', 'target': 'apply'},
                  {'source': 'apply', 'target': 'sense', 'label': '回传结果'}],
    }


def test_flowchart_supports_a_cycle_and_disconnected_node():
    svg = render_svg(ConceptGraph.model_validate(payload()))
    root = fromstring(svg)
    edges = root.findall('.//svg:polyline', NS)
    labels = [node.text for node in root.findall('.//svg:tspan', NS)]
    assert len(edges) == 3
    assert all(edge.get('marker-end') == 'url(#graph-arrow)' for edge in edges)
    assert len(edges[-1].get('points').split()) > 2
    assert {'采集数据', '计算控制量', '执行并观测', '人工校验', '回传结果'} <= set(labels)


def test_character_relationships_draw_lines_without_arrows_and_escape_labels():
    graph = ConceptGraph.model_validate({
        'kind': 'concept_graph', 'title': '红楼梦人物关系', 'directed': False,
        'nodes': [{'id': 'baoyu', 'label': '贾宝玉'}, {'id': 'daiyu', 'label': '林黛玉'},
                  {'id': 'bao', 'label': '<script>&'}],
        'edges': [{'source': 'baoyu', 'target': 'daiyu', 'label': '表兄妹'},
                  {'source': 'baoyu', 'target': 'bao', 'label': '表姐弟'}],
    })
    svg = render_svg(graph)
    root = fromstring(svg)
    assert root.find('svg:title', NS).text == graph.title
    assert len(root.findall('.//svg:polyline', NS)) == 2 and 'marker-end' not in svg
    assert root.find('.//svg:script', NS) is None and '&lt;script&gt;&amp;' in svg


@pytest.mark.parametrize('edge', [
    {'source': 'apply', 'target': 'missing'},
    {'source': 'apply', 'target': 'apply'},
    {'source': 'apply', 'target': 'sense'},
    {'source': 'apply', 'target': 'review', 'url': 'about:blank'},
])
def test_rejects_invalid_or_unsupported_edges(edge):
    data = payload()
    data['edges'].append(edge)
    with pytest.raises(ValidationError):
        ConceptGraph.model_validate(data)
