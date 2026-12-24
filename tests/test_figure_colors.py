"""Color defaults for paper and general insights. All examples are synthetic."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'skills/huawei-html-ppt/scripts'))
import diagram_audit
from diagram_components import Diagram
from figure_colors import materialize, series_colors
import ppt
from render_style_deck import chart_svg


class FigureColors(unittest.TestCase):
    def test_semantic_nodes_preserve_explicit_fills(self):
        d = Diagram('Roles')
        for i, role in enumerate(('compute', 'communication', 'cache', 'control', 'expert', 'change')):
            d.node(str(i), i * 100, 0, 80, 30, role, role=role)
        d.node('override', 0, 45, 90, 30, 'Gray', role='control', fill='#EEEEEE')
        self.assertEqual([e['fill'] for e in d.data['elements'] if e['type'] == 'rect'],
                         ['#BEE9EE', '#D0E8C4', '#FAD3BB', '#FEEEC1', '#EBB3CC', '#D8B3B3', '#EEEEEE'])

    def test_replay_previous_and_current_components(self):
        for palette in ('legacy', 'semantic'):
            d = Diagram('Routing', palette=palette)
            d.use('moe-routing', 'demo', 10, 30, 800, 230, hidden=2048, intermediate=1024,
                  experts=32, top_k=2, shared=1)
            d.contract('mechanism')
            if palette == 'legacy':
                del d.data['graph']['uses'][0]['palette']
            colors = {item.get('fill') for item in d.data['elements']}
            self.assertEqual('#EBB3CC' in colors, palette == 'semantic')
            self.assertTrue(diagram_audit.audit(d.data, True)['ok'])
            d.data['elements'][0]['fill'] = '#123456'
            self.assertFalse(diagram_audit.audit(d.data, True)['ok'])

    def test_series_colors_follow_names_and_avoid_reserved_colors(self):
        history = {}
        a, b, c = [{'name': k} for k in 'ABC']
        self.assertEqual(series_colors([a, b, c], history), ['#167B88', '#A84512', '#407528'])
        self.assertEqual(series_colors([b, a], history), ['#A84512', '#167B88'])
        self.assertEqual(series_colors([a, {**b, 'color': '#167b88'}]), ['#A84512', '#167b88'])

    def test_mark_and_legend_colors(self):
        data = {'x': [1, 2], 'series': [{'name': n, 'values': [1, 2]} for n in 'ABC']}
        for kind in ('line', 'bar'):
            svg = ET.fromstring(chart_svg({**data, 'kind': kind}))
            marks = svg.findall('{*}polyline') if kind == 'line' else svg.findall('{*}rect[@stroke-width="1"]')
            colors = [n.get('stroke' if kind == 'line' else 'fill') for n in marks]
            labels = [n.get('fill') for n in svg.findall('{*}rect[@y="15"]')]
            self.assertEqual(labels, ['#167B88', '#A84512', '#407528'])
            self.assertEqual(set(colors), set(labels))

    def test_color_values_reach_export_data_without_changing_input(self):
        series = [{'name': name, 'values': [1, 2]} for name in 'AB']
        chart = {'kind': 'line', 'series': series, 'x': [1, 2]}
        blocks = [{'type': 'chart', 'data': chart}]
        page = {'title': 'Demo', 'layout': 'insight-mechanism', 'conclusion': 'Example',
                'panels': [{'title': 'Comparison', 'blocks': blocks}]}
        spec = {'title': 'Synthetic', 'slides': [page], 'style': 'insight-analysis'}
        for kind in ('paper-analysis', 'feature-analysis'):
            request = {'content_kind': kind, 'deck': spec}
            snapshot = deepcopy(request)
            with tempfile.TemporaryDirectory() as tmp:
                result = ppt.render(request, tmp)
                saved = json.loads(Path(result['deck']).read_text(encoding='utf-8'))
                output = saved['slides'][0]['panels'][0]['blocks'][0]['data']
                self.assertEqual([s['color'] for s in output['series']], ['#167B88', '#A84512'])
            self.assertEqual(request, snapshot)
        self.assertEqual(materialize({**spec, 'style': 'technical-project'})['slides'], spec['slides'])
        items = [{'type': 'rect', 'role': 'state'}, {'type': 'rect', 'role': 'state', 'fill': 'none'}]
        blocks[0] = {'type': 'diagram', 'data': {'elements': items}}
        output = materialize(spec)['slides'][0]['panels'][0]['blocks'][0]['data']
        self.assertEqual([item['fill'] for item in output['elements']], ['#FAD3BB', 'none'])


if __name__ == '__main__':
    unittest.main()
