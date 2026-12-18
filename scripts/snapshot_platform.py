import argparse
import json
import subprocess
from pathlib import Path

from platform_bundle import (SKILL_ROOT, digest, local_path, open_zip, read_json, redact, resource_index,
                             source_files, timestamp, workflow_library_files, write_json, zip_file)


def snapshot(source, skill=SKILL_ROOT):
    source, skill = Path(source).resolve(), Path(skill).resolve()
    if not (source / 'src/App.jsx').is_file() or not (source / 'server/app.py').is_file():
        raise ValueError('source 不是 RoBIM 平台目录')
    target = skill / 'assets'
    target.mkdir(parents=True, exist_ok=True)
    commit = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=source, capture_output=True, text=True, check=True).stdout.strip()
    dirty = bool(subprocess.run(['git', 'status', '--porcelain'], cwd=source, capture_output=True, text=True, check=True).stdout.strip())
    resources = source / 'resources'
    assets = read_json(resources / 'assets.json', [])
    scenes = [read_json(path) for path in sorted((resources / 'scenes').glob('*.json'))]
    sources = {}
    with open_zip(target / 'platform-template.zip.tmp') as archive:
        for path, name in source_files(source):
            archive.write(path, name)
            sources[name] = digest(path)
        for name in ('setup_platform.py', 'platform_bundle.py', 'new_process_package.py', 'package_contract.py',
                     'install_package.py', 'test_parts.py', 'export_test_parts.py'):
            archive.write(skill / 'scripts' / name, f'tools/{name}')
        archive.write(skill / 'assets/python-requirements.lock', 'tools/python-requirements.lock')
    with open_zip(target / 'resource-library.zip.tmp') as archive:
        for asset in assets:
            for name in asset.get('files', []):
                path = local_path(resources / 'assets' / asset['id'], name)
                if not path.is_file():
                    raise ValueError(f'设备文件缺失: {asset["id"]}/{name}')
                zip_file(archive, path, f'resources/assets/{asset["id"]}/{name}')
        for path in sorted((resources / 'scenes').glob('*.json')):
            zip_file(archive, path, f'examples/scenes/{path.name}')
        for path, name in workflow_library_files(resources / 'workflows'):
            zip_file(archive, path, name)
        for name in ('assets.json', 'asset-groups.json'):
            if (resources / name).exists():
                zip_file(archive, resources / name, f'resources/{name}')
        metadata = read_json(resources / 'workflows/library.json', {'schemaVersion': 1, 'folders': [], 'placements': {}})
        archive.writestr('resources/workflows/library.json', json.dumps(metadata, ensure_ascii=False))
    archives = {}
    for name in ('platform-template.zip', 'resource-library.zip'):
        (target / f'{name}.tmp').replace(target / name)
        path = target / name
        archives[name] = {'sha256': digest(path), 'bytes': path.stat().st_size}
    index = redact(resource_index(resources, assets, scenes))
    index['templates'] = read_json(target / 'scene-templates/index.json', [])
    write_json(target / 'library-index.json', index)
    manifest = {'schemaVersion': 1, 'version': f'robim-platform-{timestamp()[:10].replace("-", "")}-{commit[:7]}',
                'createdAt': timestamp(), 'baseCommit': commit, 'includesWorkingTree': dirty,
                'archives': archives, 'sourceSha256': sources,
                'resourcePolicy': '样例场景去除凭证；客户交付仅携带选中场景及其依赖'}
    write_json(target / 'platform-manifest.json', manifest)
    return manifest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='将当前平台工作树和本地资源封装为 Skill 母版')
    parser.add_argument('--source', required=True, type=Path)
    args = parser.parse_args()
    result = snapshot(args.source)
    print(result['version'])
    for filename, info in result['archives'].items():
        print(f'{filename}: {info["bytes"] / 1024 ** 2:.1f} MB')
