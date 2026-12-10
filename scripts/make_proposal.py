import argparse
import html
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from platform_bundle import asset_digest, digest, read_json, referenced_assets, selected_scenes, timestamp, write_json


STATUS = {'pass': '已验证', 'fail': '失败', 'not_run': '未验证', 'estimate': '估算'}
LABELS = {'name': '名称', 'id': '标识', 'status': '状态', 'evidence': '依据', 'missing': '缺失信息',
          'steps': '工艺步骤', 'parameters': '参数', 'constraints': '约束条件', 'acceptance': '验收标准',
          'link': '工具连接部件', 'positionMm': 'TCP 位置（毫米）', 'mountRotationDeg': '安装姿态（度）',
          'workingAxis': '工具工作轴', 'referenceFrame': '朝向参考系', 'targetOrientation': '目标朝向',
          'freeRotation': '允许自由旋转方向', 'toleranceDeg': '朝向容差（度）', 'flangeConstraints': '法兰约束',
          'sourceTcp': '平台内 TCP 配置', 'kind': '用途', 'position': '局部位置（米）', 'rotation': '局部姿态（弧度）',
          'assetId': '设备库标识', 'model': '设备型号', 'parentId': '安装父级', 'tcpTools': '工具配置',
          'workpieceIds': '工件标识', 'version': '版本', 'type': '工艺类型', 'workpieceId': '工件',
          'robotId': '执行设备', 'tcpToolId': 'TCP', 'dependsOnIds': '前置工序', 'valueSeconds': '估算秒数',
          'method': '估算方法', 'limitations': '适用限制', 'path': '资料路径', 'description': '说明',
          'movableAssets': '可动资产', 'robotSelections': '机器人选型', 'toolExtractions': '末端工具截取',
          'urdfAssetId': 'URDF 资源', 'sourceAssetId': '来源资产', 'toolAssetId': '工具资源',
          'flangeLink': '法兰 link', 'tcpDefinitionKey': 'TCP 定义', 'screenshot': '截图证据',
          'manufacturer': '品牌', 'model': '型号', 'payloadKg': '负载（kg）', 'reachMm': '臂展（mm）',
          'reason': '选型依据', 'source': '来源', 'kind': '类型', 'joints': '关节'}
VALUES = {**STATUS, 'confirmed': '已确认', 'pending': '待确认', 'world': '世界坐标系',
          'handling': '搬运', 'waiting': '等待点', 'cutting': '切割', 'camera': '视觉检测'}


def text_value(value):
    if isinstance(value, dict):
        return '\n'.join(f'{LABELS.get(key, key)}：{text_value(item)}' for key, item in value.items()) or '无已记录项'
    if isinstance(value, list):
        if not value:
            return '无已记录项'
        if all(not isinstance(item, (dict, list)) for item in value):
            return '、'.join(text_value(item) for item in value)
        return '\n\n'.join(f'{index}. {text_value(item)}' for index, item in enumerate(value, 1))
    if value is None or value == '':
        return '未提供'
    if isinstance(value, str):
        return VALUES.get(value, value)
    return str(value)


def make_proposal(project, scene_ids=None, pdf=False):
    project = Path(project).resolve()
    requirements = read_json(project / 'delivery/requirements.json', {})
    verification = read_json(project / 'delivery/verification.json', {})
    scenes = selected_scenes(project, scene_ids)
    assets = {asset['id']: asset for asset in read_json(project / 'resources/assets.json', [])}
    title = requirements.get('projectName') or '工艺验证方案'
    sections = []

    def section(heading, entries):
        sections.append((heading, [(str(key), text_value(value)) for key, value in entries]))

    section('目标与输入', [('工艺目标', requirements.get('objective')), ('输入资料', requirements.get('inputs', [])),
                         ('生成时间', timestamp())])
    asset_modeling = requirements.get('assetModeling') or {}
    section('资产建模与选型', [('可动资产', asset_modeling.get('movableAssets', [])),
                           ('机器人选型', asset_modeling.get('robotSelections', [])),
                           ('末端工具截取', asset_modeling.get('toolExtractions', []))])
    section('工艺定义与确认', [('确认记录', requirements.get('confirmation', {})),
                            ('工艺定义', requirements.get('processDefinition', {})),
                            ('TCP 定义', requirements.get('tcpDefinition', {}))])
    for scene in scenes:
        process = scene.get('process') or {}
        devices = [{'name': instance.get('name'), 'assetId': instance.get('assetId'),
                    'model': assets.get(instance.get('assetId'), {}).get('name'),
                    'parentId': instance.get('parentId'), 'tcpTools': instance.get('tcpTools', [])}
                   for instance in scene.get('instances', [])]
        workflows = [process.get('workflow') or {}, *(process.get('workflowsByWorkpiece') or {}).values()]
        versions = {(item.get('id', ''), item.get('version'), item.get('name', '')) for item in workflows if item.get('nodes')}
        section(f'场景：{scene["name"]}', [('场景 ID', scene['id']), ('设备与构型', devices),
                ('任务', [{'name': item.get('name'), 'workpieceIds': item.get('workpieceIds')} for item in process.get('tasks', [])]),
                ('工件数', len(process.get('workpieces', []))),
                ('流程版本', [{'id': item[0], 'version': item[1], 'name': item[2]} for item in sorted(versions, key=str)]),
                ('工序', [{'name': item.get('name'), 'type': item.get('type'), 'workpieceId': item.get('workpieceId'),
                          'robotId': item.get('robotId'), 'tcpToolId': item.get('tcpToolId'),
                          'dependsOnIds': item.get('dependsOnIds', [])} for item in process.get('operations', [])])])
    checks = []
    for check in verification.get('checks', []):
        status = check.get('status', 'not_run')
        evidence = check.get('evidence', [])
        paths = [project / name for name in evidence]
        if status == 'pass' and (not evidence or not all(path.resolve().is_relative_to(project) and path.is_file() for path in paths)):
            raise ValueError(f'通过结论无有效证据: {check.get("name")}')
        checks.append((check.get('name', '检查'), {'状态': STATUS.get(status, '未知'),
                       '结论': check.get('result', ''), '证据': evidence}))
    section('验证结果', checks or [('状态', '尚未执行验证')])
    section('节拍估算', [('估算记录', verification.get('cycleEstimate', {})), ('说明', '估算不代表真实设备生产节拍')])
    section('假设、限制与待办', [('假设', requirements.get('assumptions', [])), ('待解决', requirements.get('unresolved', [])),
                              ('验证限制', verification.get('limitations', [])),
                              ('结构检查范围', '文件和引用完整性检查不等于运动、干涉或真实工艺质量验证')])
    section('启动与后续验证', [('安装', 'python tools/setup_platform.py'), ('启动', '启动平台.cmd 或 node tools/launch_platform.mjs'),
                             ('验收', '加载交付场景，检查轴关系与 TCP，规划路径并回放；按照上述证据和状态验收')])
    markdown = f'# {title}\n\n'
    body = f'<h1>{html.escape(title)}</h1>'
    for heading, entries in sections:
        markdown += f'## {heading}\n\n'
        body += f'<h2>{html.escape(heading)}</h2>'
        for label, value in entries:
            markdown += f'### {label}\n\n' + value.replace('\n', '  \n') + '\n\n'
            body += f'<h3>{html.escape(label)}</h3><pre>{html.escape(value)}</pre>'
    delivery = project / 'delivery'
    delivery.mkdir(exist_ok=True)
    (delivery / '方案.md').write_text(markdown, encoding='utf-8')
    page = '<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>' + html.escape(title) + '</title>'
    page += '<style>body{max-width:960px;margin:40px auto;padding:0 28px;font:15px/1.65 "Microsoft YaHei",sans-serif;color:#24313d}h1{border-bottom:4px solid #e77928;padding-bottom:16px}h2{margin-top:32px;color:#b65019}h3{margin-bottom:6px}pre{font:inherit;white-space:pre-wrap;overflow-wrap:anywhere;background:#f4f6f8;padding:12px;border-radius:6px}@page{size:A4;margin:18mm}h2,h3{break-after:avoid}@media print{body{margin:0;padding:0}pre{background:none}}</style><body>' + body + '</body></html>'
    (delivery / '方案.html').write_text(page, encoding='utf-8')
    if pdf:
        candidates = [shutil.which('msedge'), shutil.which('google-chrome'), shutil.which('chromium')]
        for folder in ('PROGRAMFILES', 'PROGRAMFILES(X86)', 'LOCALAPPDATA'):
            for name in ('Microsoft/Edge/Application/msedge.exe', 'Google/Chrome/Application/chrome.exe'):
                candidates.append(str(Path(os.environ.get(folder, '')) / name))
        browser = next((path for path in candidates if path and Path(path).is_file()), None)
        if not browser:
            raise RuntimeError('已生成 Markdown/HTML；未找到 Chrome/Edge，无法输出 PDF')
        with tempfile.TemporaryDirectory(prefix='robim-proposal-') as profile:
            subprocess.run([browser, '--headless', '--disable-gpu', f'--user-data-dir={profile}',
                            '--no-pdf-header-footer', f'--print-to-pdf={delivery / "方案.pdf"}',
                            (delivery / '方案.html').as_uri()], check=True, timeout=60, capture_output=True)
        if not (delivery / '方案.pdf').is_file():
            raise RuntimeError('浏览器未生成 PDF')
    tracked = ['delivery/requirements.json', 'delivery/verification.json']
    tracked.extend(f'resources/scenes/{scene["id"]}.json' for scene in scenes)
    outputs = ['delivery/方案.md', 'delivery/方案.html'] + (['delivery/方案.pdf'] if pdf else [])
    write_json(delivery / 'proposal-inputs.json', {'createdAt': timestamp(), 'sceneIds': [scene['id'] for scene in scenes],
               'sha256': {name: digest(project / name) for name in tracked if (project / name).is_file()},
               'assetsSha256': asset_digest([asset for identity, asset in assets.items() if identity in referenced_assets(scenes)]),
               'outputs': {name: digest(project / name) for name in outputs}})
    return delivery / '方案.html'


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='根据实现与验证证据生成方案')
    parser.add_argument('--project', required=True, type=Path)
    parser.add_argument('--scene-id', action='append')
    parser.add_argument('--pdf', action='store_true')
    args = parser.parse_args()
    print(make_proposal(args.project, args.scene_id, args.pdf))
