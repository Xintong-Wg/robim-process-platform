import json
import shutil
import stat
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))

from import_resources import import_assets
from init_project import initialize
from install_skill import install
from make_proposal import make_proposal
from new_process_package import scaffold
from contribute_asset import contribute_asset
from package_project import package_project
from platform_bundle import SKILL_ROOT, digest, extract_archive, read_json, verify_archives, write_json
from snapshot_platform import snapshot
from validate_project import validate_project


class DeliveryTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='robim-skill-test-')
        self.root = Path(self.temporary.name)
        self.source = self.root / 'source'
        self.skill = self.root / 'skill'
        self.project = self.root / 'customer'
        (self.source / 'src').mkdir(parents=True)
        (self.source / 'src/App.jsx').write_text('export const app = true;', encoding='utf-8')
        (self.source / 'server').mkdir()
        (self.source / 'server/app.py').write_text('app = None\n', encoding='utf-8')
        (self.source / 'dist/assets').mkdir(parents=True)
        (self.source / 'dist/index.html').write_text('<html>platform</html>', encoding='utf-8')
        (self.source / 'package.json').write_text('{}', encoding='utf-8')
        (self.source / 'package-lock.json').write_text('{}', encoding='utf-8')
        (self.source / 'node_modules').mkdir()
        (self.source / 'node_modules/excluded.js').write_text('do not ship', encoding='utf-8')
        (self.source / 'src/backup_old').mkdir()
        (self.source / 'src/backup_old/excluded.jsx').write_text('do not ship', encoding='utf-8')
        assets = [{'id': 'robot-a', 'name': 'Robot A', 'urdf': 'robot.urdf', 'files': ['robot.urdf', 'body.stl']},
                  {'id': 'robot-b', 'name': 'Robot B', 'files': ['body.stl']},
                  {'id': 'parametric', 'name': 'Parametric', 'kind': 'parametric', 'files': []}]
        write_json(self.source / 'resources/assets.json', assets)
        write_json(self.source / 'resources/asset-groups.json', {'robot-a': 'arms', 'robot-b': 'arms'})
        for identity in ('robot-a', 'robot-b'):
            folder = self.source / 'resources/assets' / identity
            folder.mkdir(parents=True)
            (folder / 'body.stl').write_text('solid body\nendsolid body\n', encoding='utf-8')
        (self.source / 'resources/assets/robot-a/robot.urdf').write_text(
            '<robot name="robot"><link name="base"><visual><geometry><mesh filename="body.stl"/>'
            '</geometry></visual></link><link name="tip"/><joint name="axis" type="revolute">'
            '<parent link="base"/><child link="tip"/><axis xyz="0 0 1"/></joint></robot>', encoding='utf-8')
        for identity, asset, workflow in (('scene-a', 'robot-a', 'flow-a'), ('scene-b', 'robot-b', 'flow-b')):
            scene = {'id': identity, 'name': identity, 'instances': [{'id': 'robot', 'assetId': asset, 'parentId': None}],
                     'process': {'tasks': [{'id': 'task', 'name': 'Task', 'workpieceIds': ['part']}],
                                 'workpieces': [{'id': 'part', 'name': 'Part'}],
                                 'operations': [{'id': 'operation', 'workpieceId': 'part', 'taskId': 'task',
                                                 'type': 'waiting', 'workflowTemplateId': workflow}],
                                 'workflow': {'id': workflow, 'name': workflow, 'version': 1,
                                              'nodes': [{'id': 'node', 'data': {'type': 'waiting'}}], 'edges': []},
                                 'post': {'password': 'fixture-only-secret'}}}
            write_json(self.source / f'resources/scenes/{identity}.json', scene)
            write_json(self.source / f'resources/workflows/{workflow}.json', {**scene['process']['workflow'], 'version': 2})
            write_json(self.source / f'resources/workflows/versions/{workflow}/1.json', scene['process']['workflow'])
        write_json(self.source / 'resources/workflows/library.json', {
            'schemaVersion': 1, 'folders': [{'id': 'line', 'name': 'Line', 'parentId': None},
                                          {'id': 'configuration', 'name': 'Config', 'parentId': 'line'},
                                          {'id': 'other', 'name': 'Other', 'parentId': None}],
            'placements': {'flow-a': {'folderId': 'configuration'}, 'flow-b': {'folderId': 'other'}}})
        shutil.copytree(SKILL_ROOT / 'scripts', self.skill / 'scripts', ignore=shutil.ignore_patterns('__pycache__'))
        (self.skill / 'assets').mkdir()
        for name in ('requirements.example.json', 'verification.example.json', 'python-requirements.lock'):
            shutil.copy2(SKILL_ROOT / 'assets' / name, self.skill / 'assets' / name)
        with patch('snapshot_platform.subprocess.run', side_effect=[SimpleNamespace(stdout='1234567890\n'), SimpleNamespace(stdout=' M src/App.jsx\n')]):
            snapshot(self.source, self.skill)

    def tearDown(self):
        self.temporary.cleanup()

    def initialize_customer(self, scene_id='scene-a'):
        initialize(self.project, 'Customer', scene_id, skill=self.skill)
        return next((self.project / 'resources/scenes').glob('*.json'))

    def confirm(self):
        requirements = read_json(self.project / 'delivery/requirements.json')
        requirements.update(objective='Fixture validation', processDefinition={
            'name': '等待', 'steps': ['抬升等待'], 'acceptance': ['等待位置可达']},
            tcpDefinition={'workingAxis': '+Z', 'referenceFrame': 'world', 'targetOrientation': '+Z upward'},
            assetModeling={'movableAssets': [], 'toolExtractions': [],
                           'robotSelections': [{'assetId': 'robot-a', 'manufacturer': 'Fixture', 'model': 'Robot A', 'status': 'confirmed'}]},
            confirmation={'status': 'confirmed', 'evidence': ['Fixture: customer supplied process and TCP definition'], 'missing': []})
        write_json(self.project / 'delivery/requirements.json', requirements)

    def test_snapshot_and_project_are_independent_and_sanitized(self):
        scene_path = self.initialize_customer()
        scene = read_json(scene_path)
        self.assertNotEqual(scene['id'], 'scene-a')
        self.assertEqual(scene['name'], 'Customer')
        self.assertEqual(scene['process']['post']['password'], '')
        self.assertEqual([asset['id'] for asset in read_json(self.project / 'resources/assets.json')], ['robot-a'])
        self.assertFalse((self.project / 'resources/assets/robot-b').exists())
        self.assertFalse((self.project / 'node_modules').exists())
        self.assertFalse((self.project / 'src/backup_old').exists())
        self.assertTrue((self.project / 'tools/setup_platform.py').is_file())
        self.assertTrue((self.project / 'tools/audit_scene_assembly.mjs').is_file())
        self.assertTrue((self.project / 'tools/validate_project.py').is_file())
        with zipfile.ZipFile(self.skill / 'assets/platform-template.zip') as archive:
            self.assertNotIn('node_modules/excluded.js', archive.namelist())
        index = read_json(self.skill / 'assets/library-index.json')
        self.assertEqual(index['workflows'][0]['folderPath'], ['Line', 'Config'])
        self.assertEqual(index['workflows'][0]['versions'], [2, 1])

    def test_initialization_never_overwrites_existing_project(self):
        self.initialize_customer()
        original = digest(self.project / 'src/App.jsx')
        with self.assertRaisesRegex(ValueError, '覆盖'):
            self.initialize_customer()
        self.assertEqual(original, digest(self.project / 'src/App.jsx'))

    def test_tampered_mother_is_rejected_before_writes(self):
        with (self.skill / 'assets/platform-template.zip').open('ab') as stream:
            stream.write(b'tampered')
        with self.assertRaisesRegex(ValueError, '校验失败'):
            self.initialize_customer()
        self.assertFalse(self.project.exists())

    def test_archive_rejects_traversal_and_symlink(self):
        for name, mode in (('../escaped.txt', 0), ('link', stat.S_IFLNK | 0o777)):
            archive_path = self.root / 'unsafe.zip'
            with zipfile.ZipFile(archive_path, 'w') as archive:
                entry = zipfile.ZipInfo(name)
                entry.external_attr = mode << 16
                archive.writestr(entry, 'outside')
            with self.assertRaises(ValueError):
                extract_archive(archive_path, self.root / 'extract')
            self.assertFalse((self.root / 'escaped.txt').exists())

    def test_empty_initialization_and_incremental_import(self):
        initialize(self.project, 'Blank', skill=self.skill)
        self.assertEqual([asset['id'] for asset in read_json(self.project / 'resources/assets.json')], ['parametric'])
        self.assertEqual(import_assets(self.project, ['robot-a'], self.skill), ['robot-a'])
        self.assertEqual(import_assets(self.project, ['robot-a'], self.skill), [])
        self.assertTrue((self.project / 'resources/assets/robot-a/robot.urdf').is_file())
        self.assertEqual(validate_project(self.project, allow_empty=True)['status'], 'pass')
        self.assertEqual(validate_project(self.project)['status'], 'fail')

    def test_validation_requires_confirmation_and_real_evidence(self):
        self.initialize_customer()
        self.assertEqual(validate_project(self.project)['status'], 'fail')
        self.confirm()
        self.assertEqual(validate_project(self.project)['status'], 'pass')
        write_json(self.project / 'delivery/verification.json', {'checks': [{'name': 'Motion', 'status': 'pass', 'evidence': []}]})
        self.assertEqual(validate_project(self.project)['status'], 'fail')
        with self.assertRaisesRegex(ValueError, '证据'):
            make_proposal(self.project)
        (self.project / 'delivery/motion.txt').write_text('fixture proof', encoding='utf-8')
        write_json(self.project / 'delivery/verification.json', {'checks': [{'name': 'Motion', 'status': 'pass', 'evidence': ['delivery/motion.txt']}]})
        self.assertEqual(validate_project(self.project)['status'], 'pass')

    def test_validation_blocks_delivery_without_tool_assembly_contract(self):
        self.initialize_customer()
        self.confirm()
        requirements = read_json(self.project / 'delivery/requirements.json')
        requirements['assetModeling']['toolExtractions'] = [{'assetId': 'robot-a'}]
        write_json(self.project / 'delivery/requirements.json', requirements)
        report = validate_project(self.project)
        self.assertTrue(any('sceneAssembly' in error for error in report['errors']))
        with self.assertRaisesRegex(ValueError, 'sceneAssembly'):
            package_project(self.project, self.root / 'blocked.zip')

    def test_validation_detects_broken_task_dependency_and_urdf(self):
        scene_path = self.initialize_customer()
        self.confirm()
        scene = read_json(scene_path)
        scene['process']['operations'][0]['dependsOnIds'] = ['operation']
        scene['process']['tasks'][0]['workpieceIds'] = []
        write_json(scene_path, scene)
        (self.project / 'resources/assets/robot-a/body.stl').unlink()
        report = validate_project(self.project)
        self.assertEqual(report['status'], 'fail')
        self.assertTrue(any('mesh' in message for message in report['errors']))
        self.assertTrue(any('依赖' in message for message in report['errors']))
        self.assertTrue(any('目标任务' in message for message in report['errors']))

    def test_validation_rejects_static_movable_structure_and_missing_tool_extraction(self):
        self.initialize_customer()
        import_assets(self.project, ['robot-b'], self.skill)
        scene_path = next((self.project / 'resources/scenes').glob('*.json'))
        scene = read_json(scene_path)
        scene['instances'].append({'id': 'static-robot', 'assetId': 'robot-b', 'parentId': None})
        write_json(scene_path, scene)
        self.confirm()
        report = validate_project(self.project)
        self.assertEqual(report['status'], 'fail')
        self.assertTrue(any('可动结构' in message for message in report['errors']))
        requirements = read_json(self.project / 'delivery/requirements.json')
        requirements['processDefinition']['steps'] = ['打磨']
        requirements['assetModeling']['toolExtractions'] = []
        write_json(self.project / 'delivery/requirements.json', requirements)
        report = validate_project(self.project)
        self.assertTrue(any('末端工具与 TCP 截图' in message for message in report['errors']))

    def test_package_prunes_unrelated_resources_and_preserves_history(self):
        self.initialize_customer()
        self.confirm()
        import_assets(self.project, ['robot-b'], self.skill)
        make_proposal(self.project)
        output = package_project(self.project, self.root / 'delivery.zip')
        with zipfile.ZipFile(output) as archive:
            names = archive.namelist()
            self.assertIn('resources/workflows/flow-a.json', names)
            self.assertIn('resources/workflows/versions/flow-a/1.json', names)
            self.assertNotIn('resources/workflows/flow-b.json', names)
            self.assertNotIn('resources/assets/robot-b/body.stl', names)
            self.assertEqual([asset['id'] for asset in json.loads(archive.read('resources/assets.json'))], ['robot-a'])
            folders = json.loads(archive.read('resources/workflows/library.json'))['folders']
            self.assertEqual({folder['id'] for folder in folders}, {'line', 'configuration'})
            proposal = archive.read('delivery/方案.html').decode('utf-8')
            self.assertIn('未验证', proposal)
            self.assertNotIn('fixture-only-secret', proposal)
            bundle = json.loads(archive.read('robim-package.json'))
            self.assertEqual(bundle['kind'], 'project-bundle')
            self.assertEqual(bundle['contractVersion'], 1)
        unpacked = self.root / 'unpacked'
        extract_archive(output, unpacked)
        self.assertEqual(validate_project(unpacked)['status'], 'pass')
        package_project(unpacked, self.root / 'repacked.zip')

    def test_package_rejects_stale_proposal(self):
        scene_path = self.initialize_customer()
        self.confirm()
        make_proposal(self.project)
        scene = read_json(scene_path)
        scene['name'] = 'Changed after proposal'
        write_json(scene_path, scene)
        with self.assertRaisesRegex(ValueError, '重新生成方案'):
            package_project(self.project, self.root / 'stale.zip')
        self.assertFalse((self.root / 'stale.zip').exists())

    def test_proposal_resolves_sources_and_locks_engineering_basis(self):
        self.initialize_customer()
        self.confirm()
        basis_path = self.project / 'delivery/engineering-basis.json'
        basis = {
            'sources': [{'id': 'manual', 'title': 'Installation manual', 'url': 'https://example.org/manual',
                         'checkedAt': '2026-12-17'}],
            'decisions': [
                {'sourceId': 'manual', 'objectId': 'tool-a', 'parameter': 'flange',
                 'pageOrClauseOrDrawing': 'Figure 5'},
                {'sourceId': 'legacy', 'url': 'https://example.org/case', 'checkedAt': '2026-12-17'},
                {'sourceId': 'missing-date', 'url': 'https://example.org/unverified'},
                {'sourceId': 'local-only', 'url': 'file:///manual.pdf', 'checkedAt': '2026-12-17'},
            ],
        }
        write_json(basis_path, basis)
        proposal = make_proposal(self.project).read_text(encoding='utf-8')
        for value in ('Installation manual', 'Figure 5', 'tool-a / flange', 'https://example.org/case'):
            self.assertIn(value, proposal)
        for value in ('missing-date', 'local-only'):
            self.assertNotIn(value, proposal)
        basis['decisions'][0]['pageOrClauseOrDrawing'] = 'Figure 6'
        write_json(basis_path, basis)
        with self.assertRaisesRegex(ValueError, 'engineering-basis'):
            package_project(self.project, self.root / 'stale-references.zip')
        basis['checkedAt'] = '2026-12-17'
        basis['decisions'][2].update(sourceId='project-date', url='https://example.org/report')
        write_json(basis_path, basis)
        self.assertIn('project-date', make_proposal(self.project).read_text(encoding='utf-8'))

    def test_scaffold_generates_pluggable_package_and_blocks_overwrite(self):
        self.initialize_customer()
        args = SimpleNamespace(category='表面处理', zone='打磨区', speed=50, travel_speed=150, tcp_tolerance=5, flange_tilt=25)
        package = scaffold(self.project, 'grinding', '打磨', args)
        self.assertEqual(package, self.project / 'resources/packages/process-package/robim.grinding')
        self.assertTrue((package / 'path.mjs').is_file())
        self.assertTrue((package / 'path.test.mjs').is_file())
        manifest = read_json(package / 'robim-package.json')
        self.assertEqual(manifest['kind'], 'process-package')
        self.assertEqual(manifest['runtimeType'], 'grinding')
        self.assertEqual(manifest['files'][0]['path'], 'path.mjs')
        self.assertFalse((self.project / 'server/skills/grinding.py').exists())
        with self.assertRaisesRegex(ValueError, '已存在'):
            scaffold(self.project, 'grinding', '打磨', args)
        with self.assertRaisesRegex(ValueError, '非法或保留'):
            scaffold(self.project, 'cutting', '切割', args)

    def test_topology_template_installs_workflow_and_workpiece(self):
        from export_test_parts import export_test_parts
        shutil.copytree(SKILL_ROOT / 'assets/scene-templates', self.skill / 'assets/scene-templates')
        initialize(self.project, 'Skeleton', skill=self.skill, template_id='fixed-station-process')
        scene = read_json(next((self.project / 'resources/scenes').glob('*.json')))
        self.assertEqual(len(scene['process']['workpieces']), 4)
        self.assertEqual(len([item for item in scene['instances'] if item.get('isTestWorkpiece')]), 4)
        self.assertEqual(scene['process']['tasks'][0]['workpieceIds'], [part['id'] for part in scene['process']['workpieces']])
        output = export_test_parts(self.project, output=self.root / 'parts.zip')
        with zipfile.ZipFile(output) as archive:
            document = json.loads(archive.read('robim-test-parts.json'))
            self.assertEqual(document['kind'], 'robim-test-parts')
            self.assertEqual(len(document['workpieces']), 4)
            self.assertEqual(len(document['meshAssets']), 1)
        workflow_id = scene['process']['workflow']['id']
        self.assertEqual([node['data']['type'] for node in scene['process']['workflow']['nodes']], ['handling', 'cutting', 'handling'])
        self.assertTrue((self.project / f'resources/workflows/versions/{workflow_id}/1.json').is_file())
        library = read_json(self.project / 'resources/workflows/library.json')
        folder = next(item for item in library['folders'] if item['name'] == '固定工位')
        parent = next(item for item in library['folders'] if item['id'] == folder['parentId'])
        self.assertEqual(parent['name'], '工艺骨架')

    def test_install_skill_supports_agents_and_rejects_overwrite(self):
        target = self.root / 'kimi-skills'
        destination = install(target_dir=target, agent='kimi', source=SKILL_ROOT)
        self.assertEqual(destination.name, 'robim-process-platform')
        self.assertTrue((destination / 'SKILL.md').is_file())
        self.assertFalse((destination / 'scripts/__pycache__').exists())
        with self.assertRaisesRegex(ValueError, '覆盖'):
            install(target_dir=target, agent='kimi', source=SKILL_ROOT)
        workbuddy = install(agent='workbuddy', scope='project', project=self.root / 'proj', source=SKILL_ROOT)
        self.assertIn('.workbuddy', workbuddy.parts)

    def test_contribute_asset_updates_master_hash_and_spec(self):
        shutil.copy2(SKILL_ROOT / 'assets/asset-spec.example.json', self.skill / 'assets/asset-spec.example.json')
        self.initialize_customer()
        import_assets(self.project, ['robot-a'], self.skill)
        with self.assertRaisesRegex(ValueError, '已存在'):
            contribute_asset(self.project, 'robot-a', skill=self.skill)
        contribute_asset(self.project, 'robot-a', skill=self.skill, overwrite=True)
        verify_archives(self.skill / 'assets')
        with zipfile.ZipFile(self.skill / 'assets/resource-library.zip') as archive:
            self.assertIn('resources/assets/robot-a/asset-spec.json', archive.namelist())
        index = read_json(self.skill / 'assets/library-index.json')
        self.assertEqual(len([asset for asset in index['assets'] if asset['id'] == 'robot-a']), 1)


if __name__ == '__main__':
    unittest.main()
