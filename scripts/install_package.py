import argparse
import sys
from pathlib import Path

from package_contract import list_packages


def main():
    parser = argparse.ArgumentParser(description='向项目安装或查看可插拔工艺包/资源包（目录或 .zip）')
    parser.add_argument('--project', required=True, type=Path, help='平台项目根目录')
    parser.add_argument('--source', type=Path, help='包含 robim-package.json 的目录或 .zip 文件')
    parser.add_argument('--overwrite', action='store_true')
    parser.add_argument('--list', action='store_true', help='列出项目已安装的包及兼容性状态')
    args = parser.parse_args()
    packages_root = args.project.resolve() / 'resources/packages'
    if args.source:
        project = args.project.resolve()
        sys.path.insert(0, str(project))
        from server.resource_install import install_resources
        installed = install_resources(args.source, project / 'resources', overwrite=args.overwrite,
                                      plugin_root=project / 'server/skills')
        print(f'已安装: {installed["id"]} v{installed["version"]} ({installed["status"]})')
    if args.list or not args.source:
        for item in list_packages(packages_root):
            print(f'{item["kind"]}\t{item["id"]}\tv{item.get("version", "-")}\t{item["status"]}\t{"; ".join(item.get("reasons", []))}')


if __name__ == '__main__':
    main()
