import argparse
import json
import tempfile
import zipfile
from pathlib import Path

from package_contract import (MANIFEST_NAME, check_compatibility, digest_file, extract_package_zip,
                              safe_relative_path, timestamp, validate_manifest, verify_package_files)


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def unpack(source, temporary, kind):
    root = Path(source).resolve()
    if root.is_file():
        extract_package_zip(root, temporary)
        root = temporary
    manifest = validate_manifest(read(root / MANIFEST_NAME))
    if manifest['kind'] != kind or 'stationVersion' in manifest:
        raise ValueError(f'请提供独立的 {kind} 包：{source}')
    compatibility = check_compatibility(manifest)
    if compatibility['reasons']:
        raise ValueError('；'.join(compatibility['reasons']))
    files = {item['path']: root / safe_relative_path(item['path']) for item in manifest['files']}
    if any(not path.resolve().is_relative_to(root) for path in files.values()):
        raise ValueError('文件超出源包目录')
    verify_package_files(root, manifest)
    return root, manifest, files


def package_station(scene_package, process_packages, output):
    output = Path(output).resolve()
    if output.suffix.lower() != '.zip' or output.exists():
        raise ValueError('请指定尚不存在的 .zip 输出文件')
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent, prefix='station-') as temporary:
        work = Path(temporary)
        _, base, files = unpack(scene_package, work / 'scene', 'scene-package')
        scene = read(files['scene.json'])
        assets = read(files['assets.json'])
        refs = scene.get('workflowRefs')
        if not refs or refs != base.get('workflowRefs'):
            raise ValueError('必须提供一致的流程版本索引')
        process = scene['process']
        used = {item['assetId'] for item in scene['instances']}
        used.update(part['meshAssetId'] for part in process['workpieces'] if part.get('meshAssetId'))
        if used - {asset['id'] for asset in assets}:
            raise ValueError('缺少设备或零件模型')
        expected = {'scene.json', 'assets.json'} | {f'assets/{asset["id"]}/{name}' for asset in assets for name in asset['files']}
        if set(files) != expected:
            raise ValueError('场景资源文件与目录不一致')
        packages = {}
        for index, source in enumerate(process_packages):
            root, manifest, payload = unpack(source, work / str(index), 'process-package')
            identity = manifest['id']
            if identity in packages or manifest.get('entry', 'path.mjs') not in payload:
                raise ValueError(f'工艺包重复或缺少入口：{identity}')
            payload[MANIFEST_NAME] = root / MANIFEST_NAME
            files.update({f'processes/{identity}/{name}': path for name, path in payload.items()})
            packages[identity] = (manifest, digest_file(root / MANIFEST_NAME),
                                  [read(payload[name]) for name in manifest['workflowTemplates']])
        dependencies = []
        for dependency in base['dependencies']:
            identity = dependency['id']
            if dependency['kind'] != 'process-package' or identity not in packages or packages[identity][0]['version'] != dependency['version']:
                raise ValueError(f'工艺依赖缺失或版本错误：{identity}')
            dependencies.append({**dependency, 'manifestSha256': packages[identity][1]})
        if set(packages) != {ref['packageId'] for ref in refs} or set(packages) != {dep['id'] for dep in dependencies}:
            raise ValueError('工艺包集合与流程来源或依赖不符')
        for ref in refs:
            manifest, checksum, templates = packages[ref['packageId']]
            if (manifest['version'] != ref['packageVersion'] or ref.get('manifestSha256', checksum) != checksum or
                    not any(item['id'] == ref['workflowId'] and item['version'] == ref['workflowVersion'] for item in templates)):
                raise ValueError(f'流程未由指定工艺包发布：{ref["workflowId"]}')
        station = validate_manifest({**base, 'stationVersion': 1, 'createdAt': timestamp(), 'dependencies': dependencies,
                                     'requiredCapabilities': sorted(set(base.get('requiredCapabilities', [])) | {'station-zip-v1'}),
                                     'files': [{'path': name, 'sha256': digest_file(path)} for name, path in sorted(files.items())]})
        if len(files) >= 5000 or sum(path.stat().st_size for path in files.values()) >= 2 * 1024 ** 3:
            raise ValueError('场景包文件过多或展开后超过 2 GB')
        archive_path = work / 'station.zip'
        with zipfile.ZipFile(archive_path, 'x', zipfile.ZIP_DEFLATED, compresslevel=4) as archive:
            archive.writestr(MANIFEST_NAME, json.dumps(station, ensure_ascii=False, indent=2))
            for name, path in sorted(files.items()):
                archive.write(path, name)
        if archive_path.stat().st_size > 1024 ** 3:
            raise ValueError('ZIP 超过平台 1 GB 限制')
        archive_path.rename(output)
    return output


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='合并已发布的场景包和工艺包，生成 RoBIM 整站 ZIP')
    parser.add_argument('--scene', required=True)
    parser.add_argument('--process', action='append', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    print(package_station(args.scene, args.process, args.output))
