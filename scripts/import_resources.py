import argparse
import json
import zipfile
from pathlib import Path

from platform_bundle import SKILL_ROOT, extract_archive, read_json, verify_archives, write_json


def import_assets(project, asset_ids, skill=SKILL_ROOT):
    project, skill = Path(project).resolve(), Path(skill).resolve()
    if not (project / 'resources/assets.json').is_file():
        raise ValueError('目标目录不是已生成的平台项目')
    verify_archives(skill / 'assets')
    existing = read_json(project / 'resources/assets.json', [])
    catalogue = {asset['id']: asset for asset in existing}
    with zipfile.ZipFile(skill / 'assets/resource-library.zip') as archive:
        library = {asset['id']: asset for asset in json.loads(archive.read('resources/assets.json'))}
        missing = set(asset_ids) - set(library)
        if missing:
            raise ValueError(f'资源不存在: {sorted(missing)}')
        incoming = [library[identity] for identity in dict.fromkeys(asset_ids) if identity not in catalogue]
        selected = {f'resources/assets/{asset["id"]}/{name}' for asset in incoming for name in asset.get('files', [])}
        if selected - set(archive.namelist()):
            raise ValueError('设备依赖文件不完整')
        if any((project / name).exists() for name in selected):
            raise ValueError('目标设备目录包含已有文件，请先检查后再导入')
    extract_archive(skill / 'assets/resource-library.zip', project, selected)
    write_json(project / 'resources/assets.json', [*existing, *incoming])
    return [asset['id'] for asset in incoming]


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='从 Skill 内置资源库向客户项目按需追加设备')
    parser.add_argument('--project', required=True, type=Path)
    parser.add_argument('--asset-id', action='append', required=True)
    args = parser.parse_args()
    print(import_assets(args.project, args.asset_id))
