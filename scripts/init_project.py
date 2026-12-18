import argparse
import json
import shutil
import uuid
import zipfile
from pathlib import Path

from platform_bundle import (SKILL_ROOT, extract_archive, local_path, read_json, referenced_assets,
                             timestamp, verify_archives, write_json)
from test_parts import create_test_workpieces


def apply_template(destination, template_id, scene, skill, test_parts_count=4, workpiece_shape='cylinder'):
    template_root = skill / 'assets' / 'scene-templates'
    template = read_json(template_root / f'{template_id}.json')
    if not template:
        available = [item['id'] for item in read_json(template_root / 'index.json', [])]
        raise ValueError(f'拓扑模板不存在: {template_id}，可选: {available}')
    workflow_id = uuid.uuid4().hex[:12]
    now = timestamp()
    workflow = {
        'id': workflow_id, 'name': template['name'], 'description': template.get('description', ''),
        'version': 1, 'loopWorkpieces': template.get('loopWorkpieces', False),
        'nodes': template['nodes'], 'edges': template['edges'], 'createdAt': now, 'updatedAt': now,
    }
    write_json(destination / f'resources/workflows/{workflow_id}.json', workflow)
    write_json(destination / f'resources/workflows/versions/{workflow_id}/1.json', workflow)
    library = read_json(destination / 'resources/workflows/library.json', {'schemaVersion': 1, 'folders': [], 'placements': {}})
    parent_id = None
    for folder_name in template.get('folderPath', ['工艺骨架']):
        existing = next((item for item in library['folders'] if item['name'] == folder_name and item.get('parentId') == parent_id), None)
        if existing:
            parent_id = existing['id']
        else:
            folder_id = uuid.uuid4().hex[:12]
            library['folders'].append({'id': folder_id, 'name': folder_name, 'parentId': parent_id})
            parent_id = folder_id
    library['placements'][workflow_id] = {'folderId': parent_id}
    write_json(destination / 'resources/workflows/library.json', library)
    template_part = template.get('workpiece') or {}
    process = scene.setdefault('process', {})
    process.setdefault('station', {'state': 'idle', 'active': [], 'completed': [], 'elapsed': {}})
    process.setdefault('trajectories', {})
    process.setdefault('planner', {'algorithm': 'RRTConnect', 'stepRad': 0.12})
    process.update(
        tasks=[{'id': f'task-{uuid.uuid4().hex[:8]}', 'name': '默认任务', 'workpieceIds': [], 'enabled': True}],
        workpieces=[],
        workflow={'id': workflow_id, 'name': workflow['name'], 'version': 1, 'nodes': workflow['nodes'], 'edges': workflow['edges']},
    )
    if test_parts_count > 0:
        create_test_workpieces(destination, scene, count=test_parts_count, shape=workpiece_shape,
                               size_mm=tuple(template_part.get('size') or [0.3, 0.24]),
                               thickness_mm=(template_part.get('thickness') or 0.012) * 1000,
                               origin=template_part.get('position') or [0.35, 0.0, 0.72])
    return workflow_id


def initialize(destination, name, scene_id=None, asset_ids=None, skill=SKILL_ROOT, template_id=None,
               test_parts_count=4, workpiece_shape='cylinder'):
    destination, skill = Path(destination).resolve(), Path(skill).resolve()
    if destination.exists() and (not destination.is_dir() or any(destination.iterdir())):
        raise ValueError('目标目录必须不存在或为空，不覆盖已有项目')
    assets_dir = skill / 'assets'
    manifest = verify_archives(assets_dir)
    with zipfile.ZipFile(assets_dir / 'resource-library.zip') as archive:
        assets = json.loads(archive.read('resources/assets.json'))
        if scene_id:
            scene_path = f'examples/scenes/{scene_id}.json'
            local_path(destination, scene_path)
            if scene_path not in archive.namelist():
                raise ValueError(f'样例场景不存在: {scene_id}')
            scene = json.loads(archive.read(scene_path))
            origin_scene = scene['id']
            scene.update(id=uuid.uuid4().hex, name=name, updatedAt=timestamp())
        else:
            origin_scene = None
            scene = {'id': uuid.uuid4().hex, 'name': name, 'description': '', 'instances': [],
                     'process': {'tasks': [], 'workpieces': [], 'operations': [], 'plans': [], 'trajectories': {},
                                 'planner': {'algorithm': 'RRTConnect', 'stepRad': 0.12},
                                 'station': {'state': 'idle', 'active': [], 'completed': [], 'elapsed': {}},
                                 'collision': {'inflationMm': 100, 'sceneInflationMm': 100, 'toolInflationMm': 100,
                                               'warningDistanceMm': 100, 'showCollision': True, 'showDistance': True}},
                     'updatedAt': timestamp()}
        selected_ids = set(asset_ids or []) | referenced_assets([scene])
        if not scene_id:
            selected_ids.update(asset['id'] for asset in assets if not asset.get('files') and not asset.get('urdf'))
        missing = selected_ids - {asset['id'] for asset in assets}
        if missing:
            raise ValueError(f'资源库中不存在设备: {sorted(missing)}')
        selected_assets = [asset for asset in assets if asset['id'] in selected_ids]
        selected_files = set()
        if 'resources/asset-groups.json' in archive.namelist():
            selected_files.add('resources/asset-groups.json')
        selected_files.update(name for name in archive.namelist() if name.startswith('resources/workflows/'))
        for asset in selected_assets:
            selected_files.update(f'resources/assets/{asset["id"]}/{name}' for name in asset.get('files', []))
        missing_files = selected_files - set(archive.namelist())
        if missing_files:
            raise ValueError(f'资源包文件缺失: {sorted(missing_files)}')
    destination.mkdir(parents=True, exist_ok=True)
    extract_archive(assets_dir / 'platform-template.zip', destination)
    extract_archive(assets_dir / 'resource-library.zip', destination, selected_files)
    write_json(destination / 'resources/assets.json', selected_assets)
    groups = read_json(destination / 'resources/asset-groups.json', {})
    write_json(destination / 'resources/asset-groups.json', {key: value for key, value in groups.items() if key in selected_ids})
    if template_id:
        apply_template(destination, template_id, scene, skill, test_parts_count, workpiece_shape)
    write_json(destination / f'resources/scenes/{scene["id"]}.json', scene)
    write_json(destination / 'delivery/platform-origin.json', {**manifest, 'exampleSceneId': origin_scene, 'customerSceneId': scene['id'], 'topologyTemplateId': template_id})
    for kind in ('requirements', 'verification'):
        value = read_json(assets_dir / f'{kind}.example.json')
        if kind == 'requirements':
            value['projectName'] = name
        write_json(destination / f'delivery/{kind}.json', value)
    (destination / 'inputs').mkdir(exist_ok=True)
    (destination / 'tools').mkdir(exist_ok=True)
    for filename in ('setup_platform.py', 'platform_bundle.py', 'new_process_package.py', 'package_contract.py',
                     'install_package.py', 'test_parts.py', 'export_test_parts.py',
                     'audit_scene_assembly.mjs', 'validate_project.py'):
        shutil.copy2(skill / 'scripts' / filename, destination / 'tools' / filename)
    shutil.copy2(skill / 'assets/python-requirements.lock', destination / 'tools/python-requirements.lock')
    (destination / '使用说明.md').write_text(
        f'# {name}\n\n首次启动自动准备项目依赖和前端构建，需要 Python 3.13+、Node.js 和网络。'
        '\n\n双击 `启动平台.cmd` 或 `start-services.bat`，也可执行 `node tools/launch_platform.mjs`。平台就绪后打开 '
        '`http://localhost:4174`。更换端口可设置 PORT 环境变量。\n\n'
        '修改流程：进入工艺配置，在左侧流程库按分类选择版本；编辑后保存新版本，点击下发选择场景、任务和工件。'
        '\n\n运行数据在 resources；需求、验证记录与方案在 delivery；原始模型放 inputs。'
        '本项目为仿真平台，验证范围与限制以 delivery 中实际记录为准。\n', encoding='utf-8')
    return destination


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='从 Skill 内置母版生成独立客户平台')
    parser.add_argument('--destination', required=True, type=Path)
    parser.add_argument('--name', required=True)
    parser.add_argument('--scene-id')
    parser.add_argument('--template', help='标准拓扑模板 ID，见 assets/scene-templates/index.json')
    parser.add_argument('--asset-id', action='append', default=[])
    parser.add_argument('--test-parts', type=int, default=4, help='默认任务创建的测试工件数量，默认 4')
    parser.add_argument('--workpiece-shape', choices=('cylinder', 'saddle', 'flat'), default='cylinder', help='测试工件曲面类型')
    args = parser.parse_args()
    print(initialize(args.destination, args.name, args.scene_id, args.asset_id, template_id=args.template,
                     test_parts_count=args.test_parts, workpiece_shape=args.workpiece_shape))
