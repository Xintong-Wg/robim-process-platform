import argparse
import json
import zipfile
from pathlib import Path

from platform_bundle import (SKILL_ROOT, digest, local_path, open_zip, read_json, redact,
                             resource_index, verify_archives, write_json)
from validate_project import MOVABLE_ASSET_PATTERN


def contribute_asset(project, asset_id, skill=SKILL_ROOT, overwrite=False, verified=False):
    project, skill = Path(project).resolve(), Path(skill).resolve()
    assets_dir = skill / 'assets'
    verify_archives(assets_dir)
    catalogue = {asset['id']: asset for asset in read_json(project / 'resources/assets.json', [])}
    if asset_id not in catalogue:
        raise ValueError(f'项目中不存在设备: {asset_id}')
    asset = catalogue[asset_id]
    if not asset.get('urdf') and not asset.get('kind') and MOVABLE_ASSET_PATTERN.search(asset.get('name', '')):
        raise ValueError(f'{asset_id}（{asset.get("name")}）是可动结构，必须先完成 URDF 或参数化轴关系建模再回流')
    source_dir = local_path(project / 'resources/assets', asset_id)
    for name in asset.get('files', []):
        if not local_path(source_dir, name).is_file():
            raise ValueError(f'设备文件缺失: {asset_id}/{name}')
    spec_path = source_dir / 'asset-spec.json'
    if not spec_path.exists():
        spec = read_json(assets_dir / 'asset-spec.example.json')
        spec.update(assetId=asset_id, name=asset.get('name', asset_id))
        spec['kinematics']['representation'] = 'urdf' if asset.get('urdf') else 'parametric' if asset.get('kind') else 'static'
        spec['verification']['status'] = 'verified' if verified else 'pending'
        write_json(spec_path, spec)
    elif read_json(spec_path, {}).get('verification', {}).get('status') != 'verified' and verified:
        spec = read_json(spec_path)
        spec['verification']['status'] = 'verified'
        write_json(spec_path, spec)

    with zipfile.ZipFile(assets_dir / 'resource-library.zip') as archive:
        library = [item for item in json.loads(archive.read('resources/assets.json')) if item['id'] != asset_id]
        if len(library) != len(json.loads(archive.read('resources/assets.json'))) and not overwrite:
            raise ValueError(f'母版资源库已存在 {asset_id}；确认更新请加 --overwrite')
        library.append(asset)
        groups = json.loads(archive.read('resources/asset-groups.json')) if 'resources/asset-groups.json' in archive.namelist() else {}
        prefix = f'resources/assets/{asset_id}/'
        kept = [(entry, archive.read(entry.filename)) for entry in archive.infolist() if not entry.filename.startswith(prefix) and entry.filename not in ('resources/assets.json', 'resources/asset-groups.json')]

    groups[asset_id] = asset.get('category', groups.get(asset_id, 'custom'))
    project_groups = read_json(project / 'resources/asset-groups.json', {})
    if asset_id in project_groups:
        groups[asset_id] = project_groups[asset_id]
    with open_zip(assets_dir / 'resource-library.zip.tmp') as target:
        for entry, data in kept:
            target.writestr(entry, data)
        target.writestr('resources/assets.json', json.dumps(redact(sorted(library, key=lambda item: item['id'])), ensure_ascii=False, indent=2) + '\n')
        target.writestr('resources/asset-groups.json', json.dumps(redact(groups), ensure_ascii=False, indent=2) + '\n')
        for path in sorted(source_dir.rglob('*')):
            if path.is_file() and path.suffix.lower() not in ('.pyc', '.tmp'):
                target.write(path, f'{prefix}{path.relative_to(source_dir).as_posix()}')
    (assets_dir / 'resource-library.zip.tmp').replace(assets_dir / 'resource-library.zip')

    manifest = read_json(assets_dir / 'platform-manifest.json')
    archive_path = assets_dir / 'resource-library.zip'
    manifest['archives']['resource-library.zip'] = {'sha256': digest(archive_path), 'bytes': archive_path.stat().st_size}
    manifest['includesWorkingTree'] = True
    write_json(assets_dir / 'platform-manifest.json', manifest)

    import tempfile
    with zipfile.ZipFile(archive_path) as updated, tempfile.TemporaryDirectory(prefix='robim-index-') as temporary:
        for name in updated.namelist():
            if name.startswith('resources/workflows/'):
                destination = local_path(temporary, name)
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(updated.read(name))
        index = resource_index(Path(temporary) / 'resources', sorted(library, key=lambda item: item['id']), [])
    index['templates'] = read_json(assets_dir / 'scene-templates/index.json', [])
    write_json(assets_dir / 'library-index.json', redact(index))
    return asset_id


def main():
    parser = argparse.ArgumentParser(description='将客户项目中已建模的设备回流到 Skill 母版资源库')
    parser.add_argument('--project', required=True, type=Path)
    parser.add_argument('--asset-id', required=True)
    parser.add_argument('--overwrite', action='store_true')
    parser.add_argument('--verified', action='store_true', help='仅在轴运动与 TCP 已验收时标记 verified')
    args = parser.parse_args()
    print(contribute_asset(args.project, args.asset_id, overwrite=args.overwrite, verified=args.verified))


if __name__ == '__main__':
    main()
