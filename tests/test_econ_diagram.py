from xml.etree.ElementTree import fromstring

import pytest
from pydantic import ValidationError

from app.coordinate_plot import CoordinateDiagram, mundell_fleming_diagram, render_svg


NS = {'svg': 'http://www.w3.org/2000/svg'}


def test_mundell_fleming_plot_draws_the_equilibrium_on_both_curves():
    root = fromstring(render_svg(mundell_fleming_diagram()))
    is_curve, lm_curve = root.findall('.//svg:polyline', NS)
    is_start, is_end = [tuple(map(float, position.split(','))) for position in is_curve.attrib['points'].split()]
    lm_start, lm_end = [tuple(map(float, position.split(','))) for position in lm_curve.attrib['points'].split()]
    marker = root.find('.//svg:circle', NS)
    x, y = [float(marker.attrib[name]) for name in ('cx', 'cy')]

    assert is_start[0] < x < is_end[0] and is_start[1] < y < is_end[1]
    assert y == pytest.approx((is_start[1] + is_end[1]) / 2, abs=0.001)
    assert x == lm_start[0] == lm_end[0]
    assert sorted((lm_start[1], lm_end[1]))[0] < y < max(lm_start[1], lm_end[1])
    assert {'产出 Y', '名义汇率 e', 'E₀', 'Y₀', 'e₀'} <= {
        node.text for node in root.findall('.//svg:text', NS)
    }


@pytest.mark.parametrize('value', [False, '3', float('inf'), float('nan'), 10**10])
def test_coordinates_reject_invalid_values(value):
    payload = mundell_fleming_diagram().model_dump()
    payload['curves'][0]['points'][0]['x'] = value
    with pytest.raises(ValidationError):
        CoordinateDiagram.model_validate(payload)


def test_svg_labels_are_text_and_shifted_curves_can_use_dashes():
    payload = mundell_fleming_diagram().model_dump()
    payload['title'] = '<svg onload="not code"> & title'
    payload['curves'][0]['label'] = 'IS shifted <1>'
    payload['curves'][0]['dashed'] = True
    root = fromstring(render_svg(CoordinateDiagram.model_validate(payload)))
    assert root.find('svg:title', NS).text == payload['title']
    assert not root.findall('.//svg:svg', NS)
    assert root.findall('.//svg:polyline', NS)[0].attrib['stroke-dasharray'] == '9 6'


def test_scatter_plot_has_numeric_axes_without_connecting_points():
    diagram = CoordinateDiagram.model_validate({
        'kind': 'coordinate_plot', 'title': '温度与压力样本', 'x_label': '温度 (°C)', 'y_label': '压力 (kPa)',
        'curves': [], 'points': [{'x': 20, 'y': 100, 'label': 'A'}, {'x': 30, 'y': 110, 'label': 'B'}],
    })
    root = fromstring(render_svg(diagram))
    assert len(root.findall('.//svg:circle', NS)) == 2
    assert not root.findall('.//svg:polyline', NS)
    assert {'20', '30', '100', '110'} <= {node.text for node in root.findall('.//svg:text', NS)}
