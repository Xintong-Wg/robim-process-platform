import argparse
import os
import re
import shutil
from pathlib import Path

from platform_bundle import SKILL_ROOT


AGENT_DIRS = {
    'kimi': ('.kimi-code', '.kimi-code'),
    'agents': ('.agents', '.agents'),
    'workbuddy': ('.workbuddy', '.workbuddy'),
    'trae': ('.trae', '.trae'),
    'codex': ('.codex', '.codex'),
    'claude': ('.claude', '.claude'),
}


def skill_name(source):
    text = (Path(source) / 'SKILL.md').read_text(encoding='utf-8-sig')
    match = re.search(r'^---\s*\n(.*?)\n---', text, re.S)
    if not match:
        raise ValueError('SKILL.md 缺少 YAML frontmatter')
    name = re.search(r'^name:\s*([^\s#]+)', match.group(1), re.M)
    description = re.search(r'^description:\s*(.+)', match.group(1), re.M)
    if not name or not description:
        raise ValueError('SKILL.md frontmatter 必须包含 name 和 description')
    return name.group(1)


def agent_root(agent, scope='user', project=None):
    if agent not in AGENT_DIRS:
        raise ValueError(f'不支持的 Agent: {agent}，可选: {", ".join(AGENT_DIRS)}')
    user_dir, project_dir = AGENT_DIRS[agent]
    if scope == 'project':
        if not project:
            raise ValueError('项目级安装需要传 --project <项目根目录>')
        return Path(project).resolve() / project_dir / 'skills'
    if agent == 'trae' and (Path.home() / '.trae-cn').is_dir() and not (Path.home() / '.trae').is_dir():
        return Path.home() / '.trae-cn' / 'skills'
    return Path.home() / user_dir / 'skills'


def install(target_dir=None, agent='kimi', scope='user', project=None, mode='copy', force=False, source=SKILL_ROOT):
    source = Path(source).resolve()
    name = skill_name(source)
    root = Path(target_dir).resolve() if target_dir else agent_root(agent, scope, project)
    destination = root / name
    if destination == source or destination in source.parents or source in destination.parents:
        raise ValueError('安装目标不能与 Skill 源目录相同或互为父子目录')
    if destination.exists():
        if not force:
            raise ValueError(f'目标已存在: {destination}；如需覆盖请加 --force')
        if destination.is_symlink() or destination.is_junction():
            destination.unlink()
        else:
            shutil.rmtree(destination)
    root.mkdir(parents=True, exist_ok=True)
    if mode == 'link':
        try:
            os.symlink(source, destination, target_is_directory=True)
            return destination
        except OSError as error:
            raise ValueError(f'创建目录链接失败（Windows 可改用默认 copy 模式）: {error}') from error
    shutil.copytree(source, destination, ignore=shutil.ignore_patterns('__pycache__', '*.pyc', '*.pyo', '.git'))
    return destination


def main():
    parser = argparse.ArgumentParser(description='将 robim-process-platform 安装到 Kimi Code / WorkBuddy / Trae(豆包) / Codex / Claude')
    parser.add_argument('--agent', choices=sorted(AGENT_DIRS), default='kimi')
    parser.add_argument('--scope', choices=('user', 'project'), default='user')
    parser.add_argument('--project', type=Path)
    parser.add_argument('--target-dir', type=Path, help='自定义 skills 根目录（优先级高于 --agent）')
    parser.add_argument('--mode', choices=('copy', 'link'), default='copy')
    parser.add_argument('--force', action='store_true')
    args = parser.parse_args()
    destination = install(args.target_dir, args.agent, args.scope, args.project, args.mode, args.force)
    print(f'已安装到: {destination}')


if __name__ == '__main__':
    main()
