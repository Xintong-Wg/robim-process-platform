import argparse
import json
import zipfile
from pathlib import Path

from platform_bundle import read_json, selected_scenes
from test_parts import build_test_parts_document


def export_test_parts(project, scene_id=None, output=None):
    project = Path(project).resolve()
    scenes = selected_scenes(project, [scene_id] if scene_id else None)
    if not scenes:
        raise ValueError('未找到场景')
    assets = read_json(project / 'resources/assets.json', [])
    output = Path(output).resolve() if output else project / 'delivery/robim-test-parts.json'
    documents = [build_test_parts_document(project, scene, assets) for scene in scenes]
    document = documents[0] if len(documents) == 1 else {
        'schemaVersion': 1, 'kind': 'robim-test-parts-collection',
        'coordinateSystem': documents[0]['coordinateSystem'], 'scenes': documents,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.suffix.lower() == '.zip':
        with zipfile.ZipFile(output, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr('robim-test-parts.json', json.dumps(document, ensure_ascii=False, indent=2) + '\n')
            for scene_doc in documents:
                for mesh in scene_doc['meshAssets']:
                    archive.write(project / mesh['sourcePath'], mesh['file'])
    else:
        output.write_text(json.dumps(document, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return output


def main():
    parser = argparse.ArgumentParser(description='导出测试件数据格式文件（robim-test-parts.json 或含 STL 网格的 .zip）')
    parser.add_argument('--project', required=True, type=Path)
    parser.add_argument('--scene-id')
    parser.add_argument('--output', type=Path, help='输出 .json 或 .zip 路径，默认 delivery/robim-test-parts.json')
    args = parser.parse_args()
    print(export_test_parts(args.project, args.scene_id, args.output))


if __name__ == '__main__':
    main()
