import argparse
import math
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from platform_bundle import (local_path, read_json, referenced_assets, selected_scenes,
                             timestamp, write_json)


def validate_workflow_delivery(project, scenes, errors):
    configured = [scene for scene in scenes if scene.get('process', {}).get('operations')]
    if not configured:
        return
    sys.path.insert(0, str(project))
    try:
        from fastapi import HTTPException
        from server.packages import process_package_skills
        from server.resource_install import validate_scene_workflows
        from server.workflows import skills
    except ImportError as error:
        errors.append(f'平台缺少工艺包流程验收入口或依赖: {error}')
        return
    finally:
        sys.path.pop(0)
    resources = project / 'resources'
    available = skills(project / 'server/skills', extra=process_package_skills(resources / 'packages'))
    for scene in configured:
        try:
            validate_scene_workflows(scene, resources, available)
        except (ValueError, KeyError, TypeError, HTTPException) as error:
            errors.append(f'{scene["name"]}: 工艺配置交付失败 {error}')


MOVABLE_ASSET_PATTERN = re.compile(r'(机器人|机械臂|机械手|地轨|龙门|桁架|导轨|外部轴|滑台|转台|变位机|翻转|翻料|输送|辊道|伺服|rgv|robot|manipulator|gantry|rail)', re.I)
ROBOT_ARM_PATTERN = re.compile(r'(机器人|机械臂|机械手|robot|manipulator)', re.I)
ROBOT_VENDOR_PATTERN = re.compile(r'(ABB|KUKA|FANUC|YASKAWA|安川|川崎|KAWASAKI|ESTUN|埃斯顿|EFORT|埃夫特)', re.I)


def is_fixed_support(asset):
    return (asset.get('metadata', {}).get('role') == 'fixed-support'
            and not asset.get('joints')
            and bool(re.search(r'底座|支座|基座|固定支撑|pedestal|base plate', asset.get('name', ''), re.I)))


def has_explicit_robot_identity(asset):
    metadata = asset.get('metadata', {})
    if metadata.get('manufacturer') and metadata.get('model'):
        return True
    name = asset.get('name', '')
    return bool(ROBOT_VENDOR_PATTERN.search(name) and re.search(r'[0-9]|IRB|KR|R-|M-', name, re.I))


def is_robot_asset(asset):
    if sum(1 for joint in asset.get('joints', []) if joint.get('type') == 'revolute') >= 6:
        return True
    return bool(asset.get('urdf') and ROBOT_ARM_PATTERN.search(asset.get('name', '')))


def validate_graph(items, dependencies, label, errors):
    identities = [item.get('id') for item in items]
    if None in identities or '' in identities or len(set(identities)) != len(identities):
        errors.append(f'{label}: ID 为空或重复')
    predecessors = {item.get('id'): set(dependencies(item)) for item in items}
    for identity, incoming in predecessors.items():
        if incoming - set(identities) or identity in incoming:
            errors.append(f'{label}: {identity} 引用无效依赖')
    visited, active = set(), set()

    def visit(identity):
        if identity in active:
            return False
        if identity in visited or identity not in predecessors:
            return True
        active.add(identity)
        if not all(visit(dependency) for dependency in predecessors[identity]):
            return False
        active.remove(identity)
        visited.add(identity)
        return True

    if not all(visit(identity) for identity in predecessors):
        errors.append(f'{label}: 依赖形成循环')


def validate_urdf(path, errors):
    try:
        robot = ET.parse(path).getroot()
        links = [item.get('name') for item in robot.findall('link')]
        if not links or len(links) != len(set(links)):
            errors.append(f'{path.name}: link 为空或重名')
        children, parents = set(), {}
        joints = [item.get('name') for item in robot.findall('joint')]
        if len(joints) != len(set(joints)):
            errors.append(f'{path.name}: joint 重名')
        for joint in robot.findall('joint'):
            parent, child = joint.find('parent'), joint.find('child')
            parent_name = parent.get('link') if parent is not None else None
            child_name = child.get('link') if child is not None else None
            if parent_name not in links or child_name not in links or child_name in children:
                errors.append(f'{path.name}: joint {joint.get("name")} 拓扑无效')
            children.add(child_name)
            parents[child_name] = parent_name
            axis = joint.find('axis')
            if axis is not None:
                values = [float(value) for value in axis.get('xyz', '').split()]
                if len(values) != 3 or not all(math.isfinite(value) for value in values) or sum(value ** 2 for value in values) < 1e-12:
                    errors.append(f'{path.name}: joint {joint.get("name")} 轴向无效')
        for link in links:
            chain = set()
            while link in parents:
                if link in chain:
                    errors.append(f'{path.name}: 运动链形成循环')
                    break
                chain.add(link)
                link = parents[link]
        if len(set(links) - children) != 1:
            errors.append(f'{path.name}: 必须有唯一根 link')
        for mesh in robot.findall('.//mesh'):
            name = mesh.get('filename', '')
            if name.startswith('package://'):
                name = name[len('package://'):].split('/', 1)[-1]
            if name and not local_path(path.parent, name).is_file():
                # Match scene.js: imported packages may flatten mesh directories.
                matches = list(path.parent.rglob(Path(name).name))
                if len(matches) != 1 or not matches[0].is_file():
                    errors.append(f'{path.name}: mesh 不存在或不唯一 {name}')
    except (ET.ParseError, ValueError) as error:
        errors.append(f'{path.name}: URDF 解析失败 {error}')


def validate_project(project, scene_ids=None, allow_empty=False):
    project = Path(project).resolve()
    errors, warnings = [], []
    scenes = selected_scenes(project, scene_ids)
    validate_workflow_delivery(project, scenes, errors)
    assets = read_json(project / 'resources/assets.json', [])
    catalogue = {asset['id']: asset for asset in assets}
    if len(catalogue) != len(assets):
        errors.append('设备目录 ID 重复')
    missing = referenced_assets(scenes) - set(catalogue)
    if missing:
        errors.append(f'场景引用不存在的设备: {sorted(missing)}')
    for asset_id in referenced_assets(scenes):
        asset = catalogue.get(asset_id, {})
        directory = local_path(project / 'resources/assets', asset_id)
        if not asset.get('urdf') and not asset.get('kind') and not is_fixed_support(asset) and MOVABLE_ASSET_PATTERN.search(asset.get('name', '')):
            errors.append(f'设备 {asset_id}（{asset.get("name")}）是可动结构，必须以 URDF 或参数化轴关系资源导入，不能作为静态网格')
        for name in asset.get('files', []):
            if not local_path(directory, name).is_file():
                errors.append(f'设备文件不存在: {asset_id}/{name}')
        if asset.get('urdf'):
            path = local_path(directory, asset['urdf'])
            if path.is_file():
                validate_urdf(path, errors)
            else:
                errors.append(f'URDF 不存在: {asset_id}/{asset["urdf"]}')
    if not scenes:
        errors.append('未找到场景')
    for scene in scenes:
        label = scene.get('name', scene['id'])
        instances = scene.get('instances', [])
        validate_graph(instances, lambda item: [item['parentId']] if item.get('parentId') else [], f'{label} 设备挂载', errors)
        process = scene.get('process') or {}
        parts = process.get('workpieces', [])
        tasks = process.get('tasks', [])
        operations = process.get('operations', [])
        if not allow_empty and (not instances or not parts or not operations):
            errors.append(f'{label}: 尚未实现设备、工件和工序')
        validate_graph(parts, lambda item: [], f'{label} 工件', errors)
        validate_graph(tasks, lambda item: [], f'{label} 任务', errors)
        part_ids = {part['id'] for part in parts}
        task_ids = {task['id'] for task in tasks}
        task_by_id = {task['id']: task for task in tasks}
        for task in tasks:
            if set(task.get('workpieceIds', [])) - part_ids:
                errors.append(f'{label}: 任务 {task["id"]} 包含不存在的工件')
        for operation in operations:
            if operation.get('workpieceId') not in part_ids:
                errors.append(f'{label}: 工序 {operation["id"]} 的工件不存在')
            if operation.get('taskId') and operation['taskId'] not in task_ids:
                errors.append(f'{label}: 工序 {operation["id"]} 的任务不存在')
            elif operation.get('taskId') and operation.get('workpieceId') not in task_by_id[operation['taskId']].get('workpieceIds', []):
                errors.append(f'{label}: 工序 {operation["id"]} 的工件不属于目标任务')
        validate_graph(operations, lambda item: item.get('dependsOnIds') or ([item['dependsOn']] if item.get('dependsOn') else []), f'{label} 工序', errors)
        workflows = [process.get('workflow') or {}, *(process.get('workflowsByWorkpiece') or {}).values()]
        for workflow in workflows:
            nodes, edges = workflow.get('nodes', []), workflow.get('edges', [])
            identities = {node['id'] for node in nodes}
            for edge in edges:
                if edge.get('source') not in identities or edge.get('target') not in identities:
                    errors.append(f'{label}: 流程连线引用无效节点')
            validate_graph(nodes, lambda node: [edge['source'] for edge in edges if edge.get('target') == node['id']], f'{label} 流程', errors)
    requirements = read_json(project / 'delivery/requirements.json', {})
    confirmation = requirements.get('confirmation', {})
    process_definition = requirements.get('processDefinition', {})
    tcp = requirements.get('tcpDefinition', {})
    confirmed = confirmation.get('status') == 'confirmed' and bool(confirmation.get('evidence')) and not confirmation.get('missing')
    defined = bool(process_definition.get('name') and process_definition.get('steps') and process_definition.get('acceptance'))
    tcp_defined = all(tcp.get(key) for key in ('workingAxis', 'referenceFrame', 'targetOrientation'))
    if not (confirmed and defined and tcp_defined):
        (warnings if allow_empty else errors).append('工艺定义、验收标准或 TCP 朝向尚未确认，不能作为完成方案交付')
    asset_modeling = requirements.get('assetModeling') or {}
    needs_assembly = bool(asset_modeling.get('sceneAssembly') or asset_modeling.get('toolExtractions')) or any(
        catalogue.get(identity, {}).get('kind') or
        sum(joint.get('type') == 'revolute' for joint in catalogue.get(identity, {}).get('joints', [])) >= 6
        for identity in referenced_assets(scenes))
    if needs_assembly and not allow_empty:
        if not asset_modeling.get('sceneAssembly'):
            errors.append('缺少 assetModeling.sceneAssembly：必须校验工具法兰配合、共面落地支撑和外部轴数量/轴值')
        else:
            command = ['node', str(Path(__file__).with_name('audit_scene_assembly.mjs')), '--project', str(project)]
            for scene in scenes:
                command.extend(['--scene-id', scene['id']])
            try:
                result = subprocess.run(command, capture_output=True, text=True, encoding='utf-8', timeout=60)
                if result.returncode:
                    errors.append('场景装配检查失败: ' + (result.stdout + result.stderr)[-1800:])
            except (OSError, subprocess.TimeoutExpired) as error:
                errors.append(f'无法运行场景装配检查，请先安装项目 Node 依赖: {error}')
    robot_selections = asset_modeling.get('robotSelections', [])
    selected_robot_ids = {item.get('assetId') for item in robot_selections
                          if item.get('status') == 'confirmed' and item.get('manufacturer') and item.get('model')}
    for asset_id in referenced_assets(scenes):
        asset = catalogue.get(asset_id, {})
        if is_robot_asset(asset) and not has_explicit_robot_identity(asset) and asset_id not in selected_robot_ids:
            errors.append(f'机器人设备 {asset_id}（{asset.get("name")}）未明确品牌型号或选型依据，请在 requirements.assetModeling.robotSelections 中记录并确认')
    process_steps = ' '.join(str(item) for item in process_definition.get('steps', []))
    if any(token in process_steps for token in ('打磨', '切割', '坡口', '倒棱')) and not asset_modeling.get('toolExtractions'):
        errors.append('切割/打磨工艺必须记录从法兰截取的末端工具与 TCP 截图确认')
    verification = read_json(project / 'delivery/verification.json', {})
    checks = verification.get('checks', [])
    for check in checks:
        if check.get('status') not in {'pass', 'fail', 'not_run', 'estimate'}:
            errors.append(f'验证状态无效: {check.get("name")}')
        evidence = check.get('evidence', [])
        if check.get('status') == 'pass' and not evidence:
            errors.append(f'通过结论缺少证据: {check.get("name")}')
        for name in evidence:
            if not local_path(project, name).is_file():
                errors.append(f'验证证据不存在: {name}')
    if not checks or any(check.get('status') != 'pass' for check in checks):
        warnings.append('部分仿真检查未通过或未运行；方案必须保留实际状态和限制')
    report = {'schemaVersion': 1, 'createdAt': timestamp(), 'status': 'fail' if errors else 'pass',
              'scope': '文件、资源与引用结构；不证明运动学、轨迹、碰撞或工艺质量',
              'sceneIds': [scene['id'] for scene in scenes], 'errors': errors, 'warnings': warnings}
    write_json(project / 'delivery/structure-validation.json', report)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='检查客户平台结构与证据完整性，不代替运动验证')
    parser.add_argument('--project', required=True, type=Path)
    parser.add_argument('--scene-id', action='append')
    parser.add_argument('--allow-empty', action='store_true')
    args = parser.parse_args()
    result = validate_project(args.project, args.scene_id, args.allow_empty)
    print(result['status'])
    for message in result['errors'] + result['warnings']:
        print(message)
    raise SystemExit(1 if result['errors'] else 0)
