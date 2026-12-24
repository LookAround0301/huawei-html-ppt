"""Public regression tests use synthetic data only; no visual-acceptance claims."""
from pathlib import Path
import copy
import json
import sys
import tempfile
import unittest
from xml.etree import ElementTree

sys.dont_write_bytecode=True
REPO=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(REPO/'skills/huawei-html-ppt/scripts'))
import ppt
import route_request
import check_package


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix='ppt-runtime-test-')
        self.path=Path(self.temp.name)
        self.insight=ppt.read(REPO/'examples/insight-request.json')
        self.project=ppt.read(REPO/'examples/project-request.json')
        for request in (self.insight,self.project):request['state_dir']=str(self.path/'state')

    def tearDown(self):self.temp.cleanup()

    def test_route_purpose_and_explicit_style(self):
        self.assertEqual(route_request.route('PCP/DCP 原理分享')['style'],'insight-analysis')
        self.assertEqual(route_request.route('PCP/DCP 技术项目 PDCP 进展评审')['style'],'technical-project')
        self.assertEqual(route_request.route('PDCP',explicit='insight-analysis')['style'],'insight-analysis')
        self.assertEqual(route_request.route('模型分析',purpose='approval')['style'],'technical-project')
        self.assertIsNone(route_request.route('做一份PPT')['style'])

    def test_style_conflict_fails(self):
        self.insight['style']='technical-project'
        with self.assertRaises(ValueError):ppt.plan(self.insight)

    def test_model_plans_use_scoped_guidance_without_modifying_units(self):
        units = ppt.seed()
        original = copy.deepcopy(units)
        for request in ({'text': '请制作模型洞察'}, {'text': '做一份模型分析'},
                        {'text': '画一张模型结构图'}, {'text': '模型 的 架构图'},
                        {'content_kind': 'model-analysis'}, {'content_kind': 'model-architecture'},
                        {'context': {'model_diagram': True}}):
            with self.subTest(request=request):
                plan = ppt.plan(request, units)
                self.assertEqual(plan['route']['style'], 'insight-analysis')
                self.assertIsNone(plan['report_kind'])
                self.assertEqual(plan['diagram_profile'], 'model-insight')
                self.assertEqual(plan['page_profile'], 'model-insight')
                self.assertEqual(plan['diagram_reference'], 'references/model-insight-diagrams.md')
                self.assertEqual(plan['diagram_renderer'], 'scripts/model_overview.cjs')
                rule = next(u['rule'] for u in plan['units'] if u['id'] == 'diagram.fidelity')
                self.assertIn('中文解释', rule['guidance'])
                self.assertNotIn('文字黑灰红', rule['guidance'])
        self.assertEqual(units, original)

    def test_model_plan_preserves_promoted_diagram_guidance(self):
        unit = next(u for u in ppt.seed() if u['id'] == 'diagram.fidelity')
        unit['revision'] += 1
        unit['rule']['guidance'] = 'Synthetic user preference for subsequent drawings.'
        plan = ppt.plan({'content_kind': 'model-analysis'}, [copy.deepcopy(unit)])
        self.assertEqual(plan['units'], [unit])
        self.assertEqual(plan['diagram_profile'], 'model-insight')

    def test_model_plan_respects_scope_and_explicit_override(self):
        units = ppt.seed()
        for request in ({'text': '技术项目进展评审'}, {'text': '缓存特性分析'},
                        {'text': '特性分析，不要画模型结构图'},
                        {'text': '讲解调度机制', 'purpose': 'understand', 'material_summary': '模型结构图'},
                        {'text': '论文分析报告，讲清模型结构图'},
                        {'content_kind': 'model-analysis', 'context': {'model_diagram': False}}):
            with self.subTest(request=request):
                plan = ppt.plan(request, units)
                self.assertIsNotNone(plan['route']['style'])
                self.assertNotIn('diagram_profile', plan)
                self.assertNotIn('page_profile', plan)
        for request in ({'text': '项目评审中补充模型结构图'},
                        {'text': '模型分析', 'style': 'technical-project'},
                        {'content_kind': 'model-architecture', 'purpose': 'approval'}):
            with self.subTest(request=request):
                plan = ppt.plan(request, units)
                self.assertEqual(plan['route']['style'], 'technical-project')
                self.assertEqual(plan['diagram_profile'], 'model-insight')
                self.assertNotIn('page_profile', plan)
        for kind in ('paper-analysis', 'feature-analysis'):
            plan = ppt.plan({'content_kind': kind, 'context': {'model_diagram': True}}, units)
            self.assertEqual(plan['diagram_profile'], 'model-insight')
            self.assertNotIn('page_profile', plan)
            self.assertEqual(plan['report_kind'], kind if kind == 'paper-analysis' else None)
        with self.assertRaisesRegex(ValueError, 'model_diagram'):
            ppt.plan({'text': '模型洞察', 'context': {'model_diagram': 'false'}}, units)

    def test_model_html_scopes_page_style_and_retains_conclusion(self):
        for key, request, model in [('model', self.insight, True), ('opt-out', self.insight, False),
                                    ('project', self.project, True)]:
            with self.subTest(key=key):
                request = copy.deepcopy(request)
                request['text'] = '模型洞察'
                request['context']['model_diagram'] = model
                result = ppt.render(request, self.path/key)
                generation = ppt.read(result['deck'])['generation']
                self.assertEqual(generation.get('diagram_profile'), 'model-insight' if model else None)
                html = Path(result['html']).read_text(encoding='utf-8')
                self.assertEqual('class="slide insight-analysis model-insight"' in html, key == 'model')
                self.assertEqual('source-lightbox' in html, key != 'opt-out')
                if key == 'model':
                    self.assertIn('#122C46', html)
                    self.assertIn('#B91B37', html)
                    self.assertIn('.model-insight h1::before', html)
                    self.assertIn('class="insight-conclusion"', html)
                if key == 'project':
                    self.assertIn('class="slide technical-project"', html)
                    self.assertIn('class="summary"', html)

    def test_examples_render_and_notes_stay_hidden(self):
        for key,request in [('insight',self.insight),('project',self.project)]:
            marker='SYNTHETIC_NOTE_NOT_VISIBLE'
            request['deck']['slides'][0]['notes']={'private_note':marker}
            result=ppt.render(request,self.path/key)
            text=Path(result['html']).read_text(encoding='utf-8')
            visible=text.split('<script type="application/json" id="deck-model">')[0]
            self.assertNotIn(marker,visible)
            self.assertIn(marker,text)
            self.assertEqual(ppt.read(result['deck'])['slides'],request['deck']['slides'])
            self.assertIn('viewer-toolbar',text)

    def test_required_conclusion_and_table_shape(self):
        deck=copy.deepcopy(self.insight['deck']);deck['slides'][0]['conclusion']=''
        self.assertFalse(ppt.validate(deck)['ok'])
        deck=copy.deepcopy(self.insight['deck'])
        deck['slides'][0]['panels'][0]['blocks'][0]['rows'][0].append('extra')
        self.assertFalse(ppt.validate(deck)['ok'])

    def test_feature_conclusions_render_text_and_paragraphs(self):
        slide=self.project['deck']['slides'][0]
        slide['header_mode']='conclusion'
        slide.pop('summary')
        slide.pop('labels')
        for paragraphs in ('A < B\nKeep the condition explicit.',
                           ['A < B', 'Use "local" results only.']):
            with self.subTest(paragraphs=paragraphs):
                slide['conclusion']=paragraphs
                self.assertTrue(ppt.validate(self.project['deck'])['ok'])
                result=ppt.render(self.project,self.path/'feature')
                text=Path(result['html']).read_text(encoding='utf-8')
                visible=text.split('<script type="application/json" id="deck-model">')[0]
                self.assertIn('class="feature-conclusion"',visible)
                self.assertIn('<p>A &lt; B',visible)
                if isinstance(paragraphs,list):
                    self.assertIn('<p>Use &quot;local&quot; results only.</p>',visible)
                else:
                    self.assertIn('A &lt; B<br>Keep the condition explicit.</p>',visible)
                self.assertEqual(ppt.read(result['deck'])['slides'][0]['conclusion'],paragraphs)

    def test_feature_conclusion_rejects_empty_or_invalid_values(self):
        slide=self.project['deck']['slides'][0]
        slide['header_mode']='conclusion'
        for value in (None, '', '  ', [], [''], ['valid', None], 42, {'text':'value'}):
            with self.subTest(value=value):
                slide['conclusion']=value
                self.assertFalse(ppt.validate(self.project['deck'])['ok'])
        slide['conclusion']='A valid conclusion.'
        slide['header_mode']='unknown'
        self.assertFalse(ppt.validate(self.project['deck'])['ok'])

    def test_project_paired_summary_remains_default(self):
        slide=self.project['deck']['slides'][0]
        for explicit in (False,True):
            with self.subTest(explicit=explicit):
                if explicit:slide['header_mode']='paired'
                self.assertTrue(ppt.validate(self.project['deck'])['ok'])
                result=ppt.render(self.project,self.path/'paired')
                text=Path(result['html']).read_text(encoding='utf-8')
                self.assertIn('<div class="summary">',text)
                self.assertNotIn('<aside class="feature-conclusion"',text)
        slide.pop('summary')
        slide['conclusion']='A conclusion does not replace a required paired summary.'
        self.assertFalse(ppt.validate(self.project['deck'])['ok'])

    def test_safe_output_name(self):
        self.insight['deck']['title']='../escape'
        with self.assertRaises(ValueError):ppt.render(self.insight,self.path/'output')

    def test_panel_widths_control_columns_and_reject_invalid_values(self):
        slide=self.insight['deck']['slides'][0]
        slide['panels']=[copy.deepcopy(slide['panels'][0]) for _ in range(2)]
        slide['panel_widths']=[1.5,1]
        self.assertTrue(ppt.validate(self.insight['deck'])['ok'])
        result=ppt.render(self.insight,self.path/'widths')
        self.assertIn('grid-template-columns:1.5fr 1fr',Path(result['html']).read_text(encoding='utf-8'))
        for widths in ([1], [0,1], [-1,1], [True,1], [float('nan'),1],
                       [float('inf'),1], '1 1', ['1',1]):
            with self.subTest(widths=widths):
                slide['panel_widths']=widths
                self.assertFalse(ppt.validate(self.insight['deck'])['ok'])

    def test_diagram_outputs_share_geometry(self):
        component=ppt.read(REPO/'skills/huawei-html-ppt/assets/units/cache-state-lanes.json')['diagram']
        slide=self.insight['deck']['slides'][0]
        slide['layout']='insight-mechanism'
        slide['panels']=[{'title':'图形接口测试','blocks':[{'type':'diagram','data':component}]}]
        ppt.render(self.insight,self.path/'diagram')
        svg=ElementTree.parse(self.path/'diagram/diagrams/01-1.svg').getroot()
        path=self.path/'diagram/diagrams'
        self.assertFalse((path/'01-1.drawio').exists())
        self.assertEqual(ppt.read(path/'01-1.json'),ppt.render_style_deck.prepare_diagram(component))
        self.insight['deck']['export_drawio']=True
        ppt.render(self.insight,self.path/'optional')
        drawio=ElementTree.parse(self.path/'optional/diagrams/01-1.drawio').getroot()
        self.assertEqual((path/'01-1.svg').read_bytes(),(self.path/'optional/diagrams/01-1.svg').read_bytes())
        self.assertEqual(svg.get('viewBox'),f"0 0 {component['width']} {component['height']}")
        self.assertEqual(len(drawio.findall('.//mxCell')),len(component['elements'])+2)

    def test_chart_numeric_axis_requires_order(self):
        self.insight['deck']['slides'][0]['panels']=[{'title':'趋势','blocks':[{'type':'chart','data':{
            'kind':'line','x':[1,4,2],'series':[{'name':'demo','values':[2,4,3]}]}}]}]
        self.assertFalse(ppt.validate(self.insight['deck'])['ok'])
        self.insight['deck']['slides'][0]['panels'][0]['blocks'][0]['data']['x']=[1,2,4]
        self.assertTrue(ppt.validate(self.insight['deck'])['ok'])

    def test_custom_series_color_matches_marks_and_legend(self):
        chart = {
            'kind': 'line',
            'x': [1, 2],
            'series': [
                {'name': 'First', 'values': [2, 3], 'color': '#167B88'},
                {'name': 'Second', 'values': [1, 2]},
            ],
        }
        deck = self.insight['deck']
        deck['slides'][0]['panels'] = [
            {'title': 'Trend', 'blocks': [{'type': 'chart', 'data': chart}]},
        ]
        namespace = {'svg': 'http://www.w3.org/2000/svg'}
        for kind, selector, attribute in (
            ('line', 'svg:polyline', 'stroke'),
            ('bar', 'svg:rect[@stroke-width="1"]', 'fill'),
        ):
            with self.subTest(kind=kind):
                chart['kind'] = kind
                result = ppt.render(self.insight, self.path/kind)
                html = Path(result['html']).read_text(encoding='utf-8')
                start = html.index('<svg ')
                end = html.index('</svg>', start) + len('</svg>')
                svg = ElementTree.fromstring(html[start:end])
                self.assertEqual(svg.find(selector, namespace).get(attribute), '#167B88')
                swatches = svg.findall('svg:rect[@y="15"]', namespace)
                self.assertEqual([cell.get('fill') for cell in swatches], ['#167B88', '#A84512'])
        chart['series'][0]['color'] = 'teal'
        self.assertTrue(any('chart series color must be #RRGGBB' in error
                            for error in ppt.validate(deck)['errors']))

    def candidate(self):
        unit={'id':'test.preference','revision':1,'kind':'preference','styles':['insight-analysis'],
              'when':{'scenario':'demo'},'rule':{'guidance':'Synthetic test rule; scoped to the demo only.'},'provenance':[]}
        req={'state_dir':str(self.path/'state'),'task_state':'completed','base_revision':0,'unit':unit,
             'evidence':[{'kind':'user-feedback','text':'Synthetic unit-test fixture; not a real user instruction.'}]}
        return req

    def test_ungrounded_and_running_feedback_rejected(self):
        req=self.candidate();req['evidence']=[]
        with self.assertRaises(ValueError):ppt.feedback(req)
        req=self.candidate();req['task_state']='running'
        with self.assertRaises(ValueError):ppt.feedback(req)

    def test_candidate_isolation_promotion_and_rollback(self):
        req=self.candidate();cid=ppt.feedback(req)['candidate_id']
        self.assertNotIn('test.preference@1',ppt.plan(self.insight)['unit_refs'])
        action={'state_dir':req['state_dir'],'candidate_id':cid}
        with self.assertRaises(ValueError):ppt.promote(action)
        case=self.path/'case.json';ppt.save(case,self.insight)
        ppt.evaluate({**action,'cases':[str(case)],'output_dir':str(self.path/'evaluation')})
        with self.assertRaises(ValueError):ppt.review({**action,'reviewer':'agent','result':'pass',
            'visual_checked':False,'rationale':'No visual check.'})
        # Temporary protocol fixture, not evidence of real visual acceptance.
        ppt.review({**action,'reviewer':'agent','result':'pass','visual_checked':True,
                    'rationale':'Synthetic state-machine fixture only; does not certify visual quality.'})
        event=ppt.promote(action)
        self.assertIn('test.preference@1',ppt.plan(self.insight)['unit_refs'])
        self.project['style']='technical-project'
        self.assertNotIn('test.preference@1',ppt.plan(self.project)['unit_refs'])
        with self.assertRaises(ValueError):ppt.feedback(req)
        ppt.rollback({'state_dir':req['state_dir'],'event_id':event['event_id']})
        self.assertNotIn('test.preference@1',ppt.plan(self.insight)['unit_refs'])

    def test_modified_replay_invalidates_review(self):
        req=self.candidate();cid=ppt.feedback(req)['candidate_id']
        action={'state_dir':req['state_dir'],'candidate_id':cid}
        case=self.path/'case.json';ppt.save(case,self.insight)
        result=ppt.evaluate({**action,'cases':[str(case)],'output_dir':str(self.path/'evaluation')})
        Path(result['cases'][0]['html']).write_text('changed',encoding='utf-8')
        with self.assertRaises(ValueError):ppt.check_evaluation(ppt.load_state(req['state_dir'])['candidates'][cid])

    def test_portable_core(self):
        self.assertTrue(check_package.check()['ok'])


if __name__=='__main__':unittest.main()
