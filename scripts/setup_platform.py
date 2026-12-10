import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path


def setup(project, cad=False):
    project = Path(project).resolve()
    if not (project / 'package-lock.json').is_file():
        raise ValueError('未找到平台 package-lock.json')
    node = shutil.which('node')
    npm = shutil.which('npm.cmd' if os.name == 'nt' else 'npm')
    if not node or not npm or sys.version_info < (3, 13):
        raise RuntimeError('本母版锁定环境需要 Node.js（支持 Vite 6）及 Python 3.13+')
    python = project / '.venv' / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
    if not python.is_file():
        subprocess.run([sys.executable, '-m', 'venv', str(project / '.venv')], check=True)
    lock = project / 'tools/python-requirements.lock'
    if not lock.is_file():
        raise ValueError('缺少母版 Python 依赖锁定文件')
    subprocess.run([str(python), '-m', 'pip', 'install', '-r', str(lock),
                    str(project / 'cutting_library')], cwd=project, check=True)
    if cad:
        subprocess.run([str(python), '-m', 'pip', 'install', 'cadquery', 'pymeshlab'], cwd=project, check=True)
    subprocess.run([npm, 'ci'], cwd=project, check=True)
    subprocess.run([npm, 'run', 'build'], cwd=project, check=True)
    print('平台已构建。双击 启动平台.cmd，或运行 node tools/launch_platform.mjs。')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='安装客户平台依赖并构建')
    parser.add_argument('--project', type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument('--cad', action='store_true')
    args = parser.parse_args()
    setup(args.project, args.cad)
