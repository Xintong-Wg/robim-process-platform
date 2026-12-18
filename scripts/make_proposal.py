import argparse
import html
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import quote, urlsplit

from platform_bundle import asset_digest, digest, local_path, read_json, referenced_assets, selected_scenes, timestamp, write_json


STATUS = {'pass': '已验证', 'fail': '失败', 'not_run': '未验证', 'estimate': '估算'}
PRESET_STATUS = {'confirmed': '已确认', 'sourced': '资料值', 'assumption': '试调假设', 'pending': '待确认'}
ENGINEERING_BASIS = 'delivery/engineering-basis.json'


def source_link(source, fallback):
    url = source.get('url') or ''
    parsed = urlsplit(url)
    if parsed.scheme in ('http', 'https') and parsed.hostname and source.get('checkedAt'):
        return (source.get('title') or fallback or parsed.hostname, url)
    return None


def engineering_references(basis, sources):
    seen = set()
    for decision in basis.get('decisions', []):
        key = decision.get('sourceId')
        source = sources.get(key, {})
        date = source.get('checkedAt') or decision.get('checkedAt')
        if not source and decision.get('url'):
            date = date or basis.get('checkedAt')
        link = source_link({'title': source.get('title'), 'url': source.get('url') or decision.get('url'),
                            'checkedAt': date}, key)
        if not link:
            continue
        usage = decision.get('usage') or ' / '.join(filter(None, (decision.get('objectId'), decision.get('parameter'))))
        location = decision.get('pageOrClauseOrDrawing') or decision.get('sourcePart') or decision.get('loc') or decision.get('path')
        row = (plain(usage), link, plain(location), date)
        if row not in seen:
            yield row
            seen.add(row)


def plain(value):
    if isinstance(value, dict):
        value = value.get('name') or value.get('description')
    if isinstance(value, list):
        return '；'.join(plain(item) for item in value)
    return ' '.join(str(value).split()) if value is not None else ''


def cell(value, markdown=False):
    label, url = value if isinstance(value, tuple) else (value, None)
    text = html.escape(plain(label) or '—')
    if markdown:
        for char in r'\|[]*`_':
            text = text.replace(char, '\\' + char)
        if url:
            target = quote(url, safe=':/?#@!$&()*+,;=%~-._')
            return f'[{text}](<{target}>)'
        return text
    return f'<a href="{html.escape(url)}">{text}</a>' if url else text


class Proposal:
    def __init__(self, title):
        self.md = ['# ' + cell(title, True)]
        self.body = [f'<h1>{cell(title)}</h1>']

    def heading(self, text):
        self.md.append('## ' + text)
        self.body.append(f'<h2>{text}</h2>')

    def paragraph(self, text):
        if text:
            self.md.append(cell(text, True))
            self.body.append(f'<p>{cell(text)}</p>')

    def image(self, path, title):
        src = quote(path.as_posix())
        self.md.append(f'![{cell(title, True)}]({src})')
        self.body.append(f'<img src="{src}" alt="{cell(title)}">')

    def steps(self, steps):
        if not steps:
            return self.paragraph('工序顺序待确认。')
        if isinstance(steps, str):
            steps = [steps]
        self.md.append('\n'.join(f'{index}. {cell(step, True)}' for index, step in enumerate(steps, 1)))
        self.body.append('<ol>' + ''.join(f'<li>{cell(step)}</li>' for step in steps) + '</ol>')

    def table(self, headers, rows, missing):
        rows = list(rows)
        if not rows:
            return self.paragraph(missing)
        lines = ['| ' + ' | '.join(headers) + ' |', '|' + '---|' * len(headers)]
        self.body.append('<table><thead><tr>' + ''.join(f'<th>{header}</th>' for header in headers) + '</tr></thead><tbody>')
        for row in rows:
            lines.append('| ' + ' | '.join(cell(value, True) for value in row) + ' |')
            self.body.append('<tr>' + ''.join(f'<td>{cell(value)}</td>' for value in row) + '</tr>')
        self.md.append('\n'.join(lines))
        self.body.append('</tbody></table>')


def make_proposal(project, scene_ids=None, pdf=False):
    project = Path(project).resolve()
    requirements = read_json(project / 'delivery/requirements.json', {})
    verification = read_json(project / 'delivery/verification.json', {})
    scenes = selected_scenes(project, scene_ids)
    assets = {asset['id']: asset for asset in read_json(project / 'resources/assets.json', [])}
    title = requirements.get('projectName') or '工艺验证方案'
    delivery = project / 'delivery'
    tracked = ['delivery/requirements.json', 'delivery/verification.json', ENGINEERING_BASIS]
    basis = read_json(project / ENGINEERING_BASIS, {})
    sources = {item['id']: item for item in basis.get('sources', []) if item.get('id')}
    process = requirements.get('processDefinition') or {}
    report = Proposal(title)

    def citation(item):
        key = item.get('sourceId')
        return source_link(sources.get(key, {}), key) or '出处待核'

    report.heading('竞品调研')
    report.table(['厂家 / 案例', '工况与做法', '借鉴与差异', '出处'],
                 ((case.get('name'), case.get('approach'), case.get('takeaway'), citation(case))
                  for case in requirements.get('competitors', [])), '暂无已核实的相关案例。')

    report.heading('工艺场景总览')
    default_image = 'delivery/scene-overview.png'
    if len(scenes) != 1 or not (project / default_image).is_file() or len(list((project / 'resources/scenes').glob('*.json'))) != 1:
        default_image = None
    for scene in scenes:
        overview = requirements.get('sceneOverviews', {}).get(scene['id'], {})
        image_path = overview.get('image', default_image)
        if image_path:
            image = local_path(project, image_path)
            if not image.is_relative_to(delivery) or not image.is_file() or image.suffix.lower() not in ('.png', '.jpg', '.jpeg', '.webp'):
                raise ValueError(f'场景总览图须为 delivery 内有效的图片文件: {scene["name"]}')
            tracked.append(image.relative_to(project).as_posix())
            report.image(image.relative_to(delivery), scene['name'])
        summary = overview.get('summary')
        if not summary:
            devices = [item.get('name') or assets.get(item.get('assetId'), {}).get('name') for item in scene.get('instances', [])]
            names = list(dict.fromkeys(filter(None, devices)))
            summary = '，'.join(filter(None, [process.get('name'), '、'.join(names[:5]) + ('等' if len(names) > 5 else '')]))
        report.paragraph(scene['name'] + ('：' + summary if summary else '') + ('' if image_path else '（全景图待补）'))
    if not scenes:
        report.paragraph(requirements.get('objective') or '场景待确定。')

    report.heading('工艺步骤')
    report.steps(process.get('stepSummary') or process.get('steps'))
    report.heading('工艺难点与关键点')
    report.paragraph(process.get('controlNote') or '待结合工况确认主要失效原因、控制措施和验收方法。')
    report.heading('常用工艺参数范围')
    report.table(['参数', '常用范围（含单位）', '适用工况', '依据'],
                 ((item.get('name'), item.get('range'), item.get('condition'), citation(item)) for item in process.get('ranges', [])),
                 '待按材料及工具规格核实常用范围。')
    report.heading('工艺参数库与用法')
    presets = process.get('parameterLibrary', [])
    report.table(['配方', '适用工况', '参数组合', '首件检查', '状态'],
                 ((item.get('name'), item.get('condition'), item.get('settings'), item.get('check'), PRESET_STATUS.get(item.get('status'), '待确认'))
                  for item in presets), '尚无可选配方，需先确认试调参数。')
    if presets:
        report.paragraph(process.get('usage') or '按工况选配方，核对参数单位后试做首件，按表中检查点复核。')

    report.heading('节拍分析')
    cycle = verification.get('cycleEstimate') or {}
    if cycle.get('breakdown'):
        report.table(['工序', '耗时（s）', '依据 / 并行关系'],
                     ((part.get('name'), part.get('seconds'), part.get('note')) for part in cycle['breakdown']), '')
    seconds = cycle.get('valueSeconds')
    duration = f'{seconds} s' if seconds not in (None, '') else '待核算'
    report.paragraph('；'.join(filter(None, [f'{cycle.get("scope") or "总时长"}：{duration}', cycle.get('method'),
                                        '瓶颈：' + cycle['bottleneck'] if cycle.get('bottleneck') else '',
                                        plain(cycle.get('limitations'))])))
    checks = verification.get('checks', [])
    notes = []
    for check in checks:
        status = check.get('status', 'not_run')
        evidence = check.get('evidence', [])
        paths = [project / name for name in evidence]
        if status == 'pass' and (not evidence or not all(path.resolve().is_relative_to(project) and path.is_file() for path in paths)):
            raise ValueError(f'通过结论无有效证据: {check.get("name")}')
        if status == 'fail':
            notes.append(f'{check.get("name", "检查")}失败：{check.get("result") or "原因待核"}')
        elif status not in STATUS:
            notes.append(f'{check.get("name", "检查")}状态未知')
    for status in ('not_run', 'estimate'):
        names = [check.get('name', '检查') for check in checks if check.get('status', 'not_run') == status]
        if names:
            notes.append(STATUS[status] + '：' + '、'.join(names))
    if not checks:
        notes.append('未验证')
    notes.extend(filter(None, [plain(verification.get('limitations')), '仿真和估算不代表实机生产节拍']))
    report.paragraph('；'.join(notes))

    report.heading('场景设计参考索引')
    report.table(['设计用途', '外部来源', '页码 / 图号', '核查日期'], engineering_references(basis, sources),
                 '待补充设计依据的外部链接及核查日期。')
    delivery.mkdir(exist_ok=True)
    (delivery / '方案.md').write_text('\n\n'.join(report.md) + '\n', encoding='utf-8')
    page = '<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>' + html.escape(title) + '</title>'
    page += """<style>
body{max-width:960px;margin:40px auto;padding:0 28px;font:15px/1.6 "Microsoft YaHei",sans-serif;color:#24313d;overflow-wrap:anywhere}
h1{border-bottom:4px solid #e77928;padding-bottom:12px}h2{color:#ab4916;font-size:1.3em;break-after:avoid}
img{display:block;max-width:100%;max-height:42vh;margin:auto;break-inside:avoid}
table{width:100%;border-collapse:collapse}th,td{text-align:left;padding:7px 10px;border-bottom:1px solid #dae0e5}
th{background:#f4f6f8}tr{break-inside:avoid}a{color:#135e8c}p,ol{margin:8px 0}
@page{size:A4;margin:16mm}@media print{body{margin:0;padding:0;font-size:10pt}img{max-height:95mm}th,td{padding:4px 6px}}
</style><body>""" + ''.join(report.body) + '</body></html>'
    (delivery / '方案.html').write_text(page, encoding='utf-8')
    if pdf:
        candidates = [shutil.which('msedge'), shutil.which('google-chrome'), shutil.which('chromium')]
        for folder in ('PROGRAMFILES', 'PROGRAMFILES(X86)', 'LOCALAPPDATA'):
            for name in ('Microsoft/Edge/Application/msedge.exe', 'Google/Chrome/Application/chrome.exe'):
                candidates.append(str(Path(os.environ.get(folder, '')) / name))
        browser = next((path for path in candidates if path and Path(path).is_file()), None)
        if not browser:
            raise RuntimeError('已生成 Markdown/HTML；未找到 Chrome/Edge，无法输出 PDF')
        with tempfile.TemporaryDirectory(prefix='robim-proposal-') as profile:
            subprocess.run([browser, '--headless', '--disable-gpu', f'--user-data-dir={profile}',
                            '--no-pdf-header-footer', f'--print-to-pdf={delivery / "方案.pdf"}',
                            (delivery / '方案.html').as_uri()], check=True, timeout=60, capture_output=True)
        if not (delivery / '方案.pdf').is_file():
            raise RuntimeError('浏览器未生成 PDF')
    tracked.extend(f'resources/scenes/{scene["id"]}.json' for scene in scenes)
    outputs = ['delivery/方案.md', 'delivery/方案.html'] + (['delivery/方案.pdf'] if pdf else [])
    write_json(delivery / 'proposal-inputs.json', {'createdAt': timestamp(), 'sceneIds': [scene['id'] for scene in scenes],
               'sha256': {name: digest(project / name) for name in tracked if (project / name).is_file()},
               'assetsSha256': asset_digest([asset for identity, asset in assets.items() if identity in referenced_assets(scenes)]),
               'outputs': {name: digest(project / name) for name in outputs}})
    return delivery / '方案.html'


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='根据实现与验证证据生成方案')
    parser.add_argument('--project', required=True, type=Path)
    parser.add_argument('--scene-id', action='append')
    parser.add_argument('--pdf', action='store_true')
    args = parser.parse_args()
    print(make_proposal(args.project, args.scene_id, args.pdf))
