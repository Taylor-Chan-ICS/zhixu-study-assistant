"""Typed diagrams stored in chat messages and served as private SVG images."""
from typing import Annotated

from pydantic import Field, TypeAdapter

from . import chen, concept_graph, coordinate_plot


MessageDiagram = Annotated[chen.ChenDiagram | coordinate_plot.CoordinateDiagram | concept_graph.ConceptGraph,
                           Field(discriminator='kind')]
_diagram_adapter = TypeAdapter(MessageDiagram)
_tool_by_kind = {'chen_er': 'chen_diagram', 'economics': 'economics_diagram',
                 'coordinate_plot': 'coordinate_plot', 'concept_graph': 'concept_graph'}
DIAGRAM_TOOLS = frozenset(_tool_by_kind.values())


def validate_diagram(diagram):
    if isinstance(diagram, chen.ChenDiagram):
        chen.diagram_layout(diagram)


def diagram_record(diagram):
    return {'tool': _tool_by_kind[diagram.kind], 'diagram': diagram.model_dump(mode='json')}


def diagram_from_trace(trace):
    if not isinstance(trace, list):
        return None
    for record in reversed(trace):
        if not isinstance(record, dict) or record.get('tool') not in DIAGRAM_TOOLS:
            continue
        try:
            diagram = _diagram_adapter.validate_python(record.get('diagram'))
            if record['tool'] != _tool_by_kind[diagram.kind]:
                return None
            validate_diagram(diagram)
            return diagram
        except (ValueError, TypeError):
            return None
    return None


def message_diagram(message):
    if message.role == 'assistant' and message.status == 'success' and isinstance(message.id, int) and message.id > 0:
        return diagram_from_trace(message.tool_trace)
    return None


def diagram_descriptor(message):
    diagram = message_diagram(message)
    if diagram is None:
        return None
    url = f'/api/v1/messages/{message.id}/diagram.svg'
    return {'kind': diagram.kind, 'title': diagram.title, 'svg_url': url, 'download_url': url + '?download=true'}


def render_svg(diagram):
    if isinstance(diagram, chen.ChenDiagram):
        return chen.render_svg(diagram)
    if isinstance(diagram, concept_graph.ConceptGraph):
        return concept_graph.render_svg(diagram)
    return coordinate_plot.render_svg(diagram)
