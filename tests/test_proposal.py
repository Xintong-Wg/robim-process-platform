import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))

from make_proposal import make_proposal
from platform_bundle import digest, read_json, write_json


class ProposalTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.project = Path(temporary.name)
        self.delivery = self.project / 'delivery'
        self.delivery.mkdir()
        for identity in ('left', 'right'):
            write_json(self.project / f'resources/scenes/{identity}.json', {'id': identity, 'name': identity})

    def test_selected_overview_recipe_and_parallel_cycle(self):
        image = self.delivery / 'cell A.png'
        image.write_bytes(b'fixture')
        source = {'id': 'case', 'title': '案例', 'url': 'https://example.org/case', 'checkedAt': '2026-12-17'}
        write_json(self.delivery / 'engineering-basis.json', {
            'sources': [source], 'decisions': [{'sourceId': 'case', 'usage': '夹具设计', 'loc': '图 2'}]})
        write_json(self.delivery / 'requirements.json', {
            'competitors': [{'name': 'A | B', 'approach': '双工位', 'takeaway': '共用夹具', 'sourceId': 'case'}],
            'sceneOverviews': {'left': {'image': 'delivery/cell A.png', 'summary': '单臂上下料'},
                               'right': {'image': 'delivery/missing.png'}},
            'tcpDefinition': {'link': 'internal-test-link'},
            'processDefinition': {'steps': ['上料', '加工', '下料'], 'controlNote': '复查定位 <基准>',
                                  'ranges': [{'name': '进给', 'range': '10–20 mm/s', 'sourceId': 'case'}],
                                  'parameterLibrary': [{'name': '试调 A', 'settings': '进给 12 mm/s',
                                                        'status': 'assumption', 'check': '核对尺寸'}],
                                  'usage': '试件合格后复核进给。'}})
        write_json(self.delivery / 'verification.json', {
            'checks': [{'name': '定位', 'status': 'fail', 'result': '偏移超差'}],
            'cycleEstimate': {'scope': '单件', 'method': '仿真', 'valueSeconds': 12, 'bottleneck': '加工',
                              'breakdown': [{'name': '备料', 'seconds': 5, 'note': '并行'}, {'name': '加工', 'seconds': 12}]}})
        page = make_proposal(self.project, ['left']).read_text(encoding='utf-8')
        markdown = (self.delivery / '方案.md').read_text(encoding='utf-8')
        self.assertEqual(page.count('<table>'), 5)
        self.assertIn('A \\| B', markdown)
        self.assertIn('src="cell%20A.png"', page)
        self.assertIn('复查定位 &lt;基准&gt;', page)
        for output in (page, markdown):
            for item in ('单臂上下料', '10–20 mm/s', '12 mm/s', '试调假设', '试件合格后复核进给', '单件：12 s',
                         '偏移超差', '瓶颈：加工', source['url'], '夹具设计', '图 2'):
                self.assertIn(item, output)
            self.assertNotIn('17 s', output)
            self.assertNotIn('internal-test-link', output)
        provenance = read_json(self.delivery / 'proposal-inputs.json')
        self.assertEqual(provenance['sha256']['delivery/cell A.png'], digest(image))

    def test_incomplete_legacy_inputs_do_not_invent_values(self):
        write_json(self.delivery / 'requirements.json', {'processDefinition': {'parameters': {'speed': 12345}}})
        page = make_proposal(self.project).read_text(encoding='utf-8')
        self.assertNotIn('12345', page)
        self.assertNotIn('None s', page)
        self.assertIn('未验证', page)
        self.assertIn('待核算', page)

    def test_missing_overview_or_evidence_stops_export(self):
        write_json(self.delivery / 'requirements.json', {'sceneOverviews': {'left': {'image': 'delivery/lost.png'}}})
        with self.assertRaisesRegex(ValueError, '总览图'):
            make_proposal(self.project)
        write_json(self.delivery / 'verification.json', {'checks': [{'name': '回放', 'status': 'pass'}]})
        with self.assertRaisesRegex(ValueError, '证据'):
            make_proposal(self.project, ['right'])
