import hashlib
import json
import re
import shutil
import stat
import zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath


SKILL_ROOT = Path(__file__).resolve().parent.parent
BUILTIN_ASSETS = {'builtin-marker-zone'}
SOURCE_DIRS = {'src', 'server', 'public', 'docs', 'test', 'scripts', 'cutting_library', 'dist'}
ROOT_FILES = {'package.json', 'package-lock.json', 'index.html', 'vite.config.js',
              '.gitignore', 'README.md', 'start-services.bat', '启动平台.cmd'}
EXCLUDED_DIRS = {'node_modules', '.venv', 'venv', '.git', '__pycache__', '.pytest_cache',
                 '.runtime', '.uploads', 'backups', 'build', 'memory'}
EXCLUDED_SUFFIXES = {'.zip', '.tgz', '.log', '.pyc', '.pyo', '.tmp'}


def read_json(path, fallback=None):
    return json.loads(Path(path).read_text(encoding='utf-8-sig')) if Path(path).exists() else fallback


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec='seconds').replace('+00:00', 'Z')


def digest(path):
    checksum = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            checksum.update(block)
    return checksum.hexdigest()


def asset_digest(assets):
    value = json.dumps(sorted(assets, key=lambda item: item['id']), ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(value.encode('utf-8')).hexdigest()


def local_path(root, name):
    relative = PurePosixPath(str(name).replace('\\', '/'))
    if relative.is_absolute() or '..' in relative.parts or ':' in str(relative):
        raise ValueError(f'非法相对路径: {name}')
    root = Path(root).resolve()
    target = (root / str(relative)).resolve()
    if not target.is_relative_to(root):
        raise ValueError(f'路径超出项目: {name}')
    return target


def redact(value):
    if isinstance(value, dict):
        return {key: '' if re.search(r'password|passwd|secret|token|api.?key|credential', key, re.I)
                else redact(item) for key, item in value.items()}
    if isinstance(value, list):
        return [redact(item) for item in value]
    return value


def source_files(root):
    root = Path(root)
    for directory in sorted(SOURCE_DIRS):
        folder = root / directory
        if not folder.exists():
            continue
        for path in sorted(folder.rglob('*')):
            relative = path.relative_to(root)
            if path.is_file() and not path.is_symlink() and not any(
                part in EXCLUDED_DIRS or part.startswith('backup_') or part.endswith('.egg-info')
                for part in relative.parts
            ) and path.suffix.lower() not in EXCLUDED_SUFFIXES:
                yield path, relative.as_posix()
    for path in sorted(root.iterdir()):
        if path.is_file() and (path.name in ROOT_FILES or path.suffix == '.js'):
            yield path, path.name
    launcher = root / 'tools/launch_platform.mjs'
    if launcher.is_file():
        yield launcher, 'tools/launch_platform.mjs'


def zip_file(archive, path, name):
    if path.suffix == '.json':
        archive.writestr(name, json.dumps(redact(read_json(path)), ensure_ascii=False, indent=2) + '\n')
    else:
        archive.write(path, name)


def open_zip(path):
    return zipfile.ZipFile(path, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=1)


def extract_archive(path, destination, selected=None):
    with zipfile.ZipFile(path) as archive:
        entries = archive.infolist()
        for entry in entries:
            local_path(destination, entry.filename)
            if stat.S_ISLNK(entry.external_attr >> 16):
                raise ValueError(f'压缩包不接受符号链接: {entry.filename}')
        for entry in entries:
            if entry.is_dir() or (selected is not None and entry.filename not in selected):
                continue
            target = local_path(destination, entry.filename)
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(entry) as incoming, target.open('wb') as outgoing:
                shutil.copyfileobj(incoming, outgoing)


def verify_archives(assets):
    manifest = read_json(assets / 'platform-manifest.json')
    if not manifest:
        raise ValueError('Skill 尚未生成平台母版，请先运行 snapshot_platform.py')
    for name, item in manifest['archives'].items():
        path = local_path(assets, name)
        if not path.is_file() or digest(path) != item['sha256']:
            raise ValueError(f'母版校验失败: {name}')
    return manifest


def referenced_assets(scenes):
    return {instance['assetId'] for scene in scenes for instance in scene.get('instances', [])
            if instance.get('assetId') and instance['assetId'] not in BUILTIN_ASSETS}


def workflow_references(scenes):
    references = set()
    for scene in scenes:
        references.update(item['workflowId'] for item in scene.get('workflowRefs', []))
        process = scene.get('process') or {}
        for item in [process.get('workflow') or {}, *(process.get('workflowsByWorkpiece') or {}).values()]:
            if item.get('id'):
                references.add(item['id'])
        for item in [*process.get('operations', []), *process.get('workflowDeployments', [])]:
            identity = item.get('workflowTemplateId') or item.get('workflowId')
            if identity:
                references.add(identity)
    return references


def workflow_library_files(root, identities=None):
    root = Path(root)
    for path in sorted(root.rglob('*.json')) if root.exists() else []:
        relative = path.relative_to(root)
        if path.name == 'library.json' and len(relative.parts) == 1:
            continue
        identity = relative.parts[1] if relative.parts[0] == 'versions' and len(relative.parts) == 3 else path.stem
        if identities is None or identity in identities:
            yield path, f'resources/workflows/{relative.as_posix()}'


def filtered_library(metadata, identities):
    placements = {key: value for key, value in metadata.get('placements', {}).items() if key in identities}
    folders = {folder['id']: folder for folder in metadata.get('folders', [])}
    keep = set()
    for placement in placements.values():
        identity = placement.get('folderId')
        while identity in folders and identity not in keep:
            keep.add(identity)
            identity = folders[identity].get('parentId')
    return {**metadata, 'folders': [folder for identity, folder in folders.items() if identity in keep],
            'placements': placements}


def resource_index(root, assets, scenes):
    metadata = read_json(root / 'workflows/library.json', {})
    folders = {item['id']: item for item in metadata.get('folders', [])}
    workflows = []
    for path in sorted((root / 'workflows').glob('*.json')):
        workflow = read_json(path)
        if path.name == 'library.json' or not isinstance(workflow, dict) or 'nodes' not in workflow:
            continue
        folder_id = metadata.get('placements', {}).get(workflow['id'], {}).get('folderId')
        parts, visited = [], set()
        while folder_id in folders and folder_id not in visited:
            visited.add(folder_id)
            parts.insert(0, folders[folder_id]['name'])
            folder_id = folders[folder_id].get('parentId')
        history = [read_json(item) for item in (root / 'workflows/versions' / workflow['id']).glob('*.json')]
        versions = {item.get('version', 1) for item in [workflow, *history]}
        workflows.append({'id': workflow['id'], 'name': workflow['name'], 'version': workflow.get('version', 1),
                          'folderPath': parts, 'versions': sorted(versions, reverse=True),
                          'componentTypes': sorted({node.get('data', {}).get('type', '') for node in workflow['nodes']})})
    return {'schemaVersion': 1, 'createdAt': timestamp(), 'assets': assets,
            'scenes': [{'id': scene['id'], 'name': scene['name'], 'description': scene.get('description', ''),
                        'assetIds': sorted(referenced_assets([scene])),
                        'workflowIds': sorted(workflow_references([scene]))} for scene in scenes],
            'folders': list(folders.values()), 'workflows': workflows}


def selected_scenes(project, identities=None):
    scenes = [read_json(path) for path in sorted((project / 'resources/scenes').glob('*.json'))]
    if identities:
        missing = set(identities) - {scene['id'] for scene in scenes}
        if missing:
            raise ValueError(f'场景不存在: {sorted(missing)}')
        scenes = [scene for scene in scenes if scene['id'] in identities]
    return scenes
