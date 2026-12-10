import argparse
import json
import zipfile
from pathlib import Path

from platform_bundle import (asset_digest, digest, filtered_library, local_path, open_zip, read_json, referenced_assets,
                             selected_scenes, source_files, timestamp, workflow_library_files,
                             workflow_references)
from validate_project import validate_project


def package_project(project, output, scene_ids=None):
    project, output = Path(project).resolve(), Path(output).resolve()
    if output.exists():
        raise ValueError('输出文件已存在，请使用新文件名')
    report = validate_project(project, scene_ids)
    if report['errors']:
        raise ValueError('项目结构或需求确认未完成: ' + '; '.join(report['errors']))
    if not (project / 'dist/index.html').is_file():
        raise ValueError('缺少生产构建，请先运行 npm run build')
    scenes = selected_scenes(project, scene_ids)
    provenance = read_json(project / 'delivery/proposal-inputs.json', {})
    if set(provenance.get('sceneIds', [])) != {scene['id'] for scene in scenes}:
        raise ValueError('方案场景与交付场景不一致，请按本次场景重新生成方案')
    for name, checksum in {**provenance.get('sha256', {}), **provenance.get('outputs', {})}.items():
        path = local_path(project, name)
        if not path.is_file() or digest(path) != checksum:
            raise ValueError(f'方案或输入已变化，请重新生成方案: {name}')
    if not provenance.get('outputs'):
        raise ValueError('请先生成方案')
    selected_assets = referenced_assets(scenes)
    assets = [asset for asset in read_json(project / 'resources/assets.json', []) if asset['id'] in selected_assets]
    if asset_digest(assets) != provenance.get('assetsSha256'):
        raise ValueError('设备定义已变化，请重新生成方案')
    selected_workflows = workflow_references(scenes)
    metadata = read_json(project / 'resources/workflows/library.json', {'schemaVersion': 1, 'folders': [], 'placements': {}})
    files = dict((name, path) for path, name in source_files(project))
    for folder in ('tools', 'delivery', 'inputs'):
        for path in sorted((project / folder).rglob('*')):
            if path.is_file() and path.name != 'package-manifest.json' and path.suffix not in {'.pyc', '.zip', '.log'} and '__pycache__' not in path.parts:
                files[path.relative_to(project).as_posix()] = path
    for name in ('启动平台.cmd', '使用说明.md'):
        path = project / name
        if not path.is_file():
            raise ValueError(f'缺少交付入口: {name}')
        files[name] = path
    for scene in scenes:
        name = f'resources/scenes/{scene["id"]}.json'
        files[name] = local_path(project, name)
    for asset in assets:
        for name in asset.get('files', []):
            relative = f'resources/assets/{asset["id"]}/{name}'
            files[relative] = local_path(project, relative)
    files.update((name, path) for path, name in workflow_library_files(project / 'resources/workflows', selected_workflows))
    for name, path in files.items():
        if path == output or not path.resolve().is_relative_to(project):
            raise ValueError(f'交付文件超出项目或指向输出包: {name}')
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_name(output.name + '.tmp')
    if temporary.exists():
        raise ValueError('临时输出文件已存在')
    with open_zip(temporary) as archive:
        for name, path in sorted(files.items()):
            archive.write(path, name)
        archive.writestr('resources/assets.json', json.dumps(assets, ensure_ascii=False, indent=2))
        groups = read_json(project / 'resources/asset-groups.json', {})
        archive.writestr('resources/asset-groups.json', json.dumps({key: value for key, value in groups.items() if key in selected_assets}))
        archive.writestr('resources/workflows/library.json', json.dumps(filtered_library(metadata, selected_workflows), ensure_ascii=False))
        archive.writestr('delivery/package-manifest.json', json.dumps({'createdAt': timestamp(),
                          'sceneIds': [scene['id'] for scene in scenes], 'assetIds': sorted(selected_assets),
                          'workflowIds': sorted(selected_workflows), 'structureStatus': report['status'],
                          'verificationWarnings': report['warnings']}, ensure_ascii=False, indent=2))
    with zipfile.ZipFile(temporary) as archive:
        bad_file = archive.testzip()
        if bad_file:
            raise ValueError(f'压缩包校验失败: {bad_file}')
    temporary.replace(output)
    return output


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='交付所选场景、依赖资源与对应方案')
    parser.add_argument('--project', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--scene-id', action='append')
    args = parser.parse_args()
    print(package_project(args.project, args.output, args.scene_id))
