import argparse
import json
import re
import zipfile
from pathlib import Path

from package_contract import (MANIFEST_NAME, PACKAGE_KINDS, PLATFORM_CAPABILITIES, build_manifest,
                              digest_file, install_package, list_packages, validate_manifest,
                              verify_package_files)


TYPE_PATTERN = re.compile(r'^[a-z][a-z0-9_-]{0,31}$')
RESERVED_TYPES = {'handling', 'cutting', 'camera', 'waiting', 'home', 'decision'}


def path_module(type_name, label, runtime_type):
    component = runtime_type[0].upper() + runtime_type[1:]
    return f'''const finite = value => Number.isFinite(Number(value)) ? Number(value) : 0;

function buildQuaternion(THREE, normal, tangent, freeRoll = false) {{
  const z = normal.clone().normalize();
  let y = tangent.clone().projectOnPlane(z);
  if (y.lengthSq() < 1e-10 || freeRoll) {{
    const reference = Math.abs(z.z) > 0.99 ? new THREE.Vector3(1, 0, 0) : new THREE.Vector3(0, 0, 1);
    y = reference.projectOnPlane(z);
  }}
  y.normalize();
  const x = new THREE.Vector3().crossVectors(y, z).normalize();
  return new THREE.Quaternion().setFromRotationMatrix(new THREE.Matrix4().makeBasis(x, y, z)).toArray();
}}

export function generate{component}Path(THREE, operation, workpiece) {{
  if (!workpiece) throw new Error('{label}工序需要选择工件');
  const origin = new THREE.Vector3(...(workpiece.position || [0, 0, 0]));
  const rotation = new THREE.Euler(...(workpiece.rotation || [0, 0, 0]), 'ZYX');
  const size = (workpiece.size?.length ? workpiece.size : [0.4, 0.3]).map(value => Math.max(0.01, finite(value)));
  const thickness = Math.max(0, finite(workpiece.thickness));
  const step = Math.max(0.005, finite(operation.stepMm ?? 20) / 1000);
  const standoff = Math.max(0, finite(operation.standoffMm ?? 5) / 1000);
  const safe = Math.max(0.01, finite(operation.safeHeightMm ?? 100) / 1000);
  const freeRoll = operation.freeRoll === true;
  const normal = new THREE.Vector3(0, 0, 1).applyEuler(rotation);
  const tangent = new THREE.Vector3(1, 0, 0).applyEuler(rotation);
  const tcpQuaternion = buildQuaternion(THREE, normal, tangent, freeRoll);
  const rows = Math.max(2, Math.ceil(size[1] / step) + 1);
  const processPoints = [];
  for (let row = 0; row < rows; row++) {{
    const localY = -size[1] / 2 + (size[1] * row) / (rows - 1);
    const xs = row % 2 === 0 ? [-size[0] / 2, size[0] / 2] : [size[0] / 2, -size[0] / 2];
    for (const localX of xs) {{
      const point = new THREE.Vector3(localX, localY, thickness + standoff).applyEuler(rotation).add(origin);
      processPoints.push({{ kind: '{runtime_type}', processSource: '{runtime_type}', position: point.toArray(), tcpQuaternion, freeRoll }});
    }}
  }}
  const first = new THREE.Vector3(...processPoints[0].position).addScaledVector(normal, safe);
  const last = new THREE.Vector3(...processPoints.at(-1).position).addScaledVector(normal, safe);
  return [
    {{ kind: 'approach', position: first.toArray() }},
    ...processPoints,
    {{ kind: 'retract', position: last.toArray() }},
  ];
}}

export function register({{ registerProcessStrategy, THREE }}) {{
  registerProcessStrategy({{
    type: {json.dumps(runtime_type)},
    label: {json.dumps(label, ensure_ascii=False)},
    description: {json.dumps(f'{label}工艺路径生成与全姿态规划', ensure_ascii=False)},
    defaults: {json.dumps({
        'kind': 'process', 'category': '工艺', 'zone': '工艺区', 'safeHeightMm': 100,
        'pointSpeedMmS': 50, 'travelSpeedMmS': 150, 'tcpToleranceDeg': 180,
        'flangeTiltLimitDeg': 360, 'enforceFullPose': True,
    }, ensure_ascii=False)},
    poseConstraints: {{ workingAxis: '+Z', referenceFrame: 'surface-normal', lockRoll: true, tcpToleranceDeg: 180, flangeTiltLimitDeg: 360 }},
    parameters: [
      {{ key: 'stepMm', label: '路径步距', unit: 'mm', default: 20, min: 1 }},
      {{ key: 'standoffMm', label: '工具悬空高度', unit: 'mm', default: 5, min: 0 }},
      {{ key: 'freeRoll', label: '允许绕工具轴自转', type: 'checkbox', default: false }},
    ],
    generate: (operation, workpiece) => generate{component}Path(THREE, operation, workpiece),
  }});
}}
'''


def test_module_standalone(type_name):
    component = type_name[0].upper() + type_name[1:]
    return f'''import assert from 'node:assert/strict';
import test from 'node:test';
import * as THREE from 'three';
import {{ generate{component}Path }} from './path.mjs';

test('{type_name} 第一层：纯几何路径点间距、单位和进出刀正确', () => {{
  const operation = {{ type: '{type_name}', stepMm: 50, standoffMm: 5, safeHeightMm: 100 }};
  const workpiece = {{ id: 'plate', position: [0, 0, 0], rotation: [0, 0, 0], size: [0.4, 0.3], thickness: 0.01 }};
  const points = generate{component}Path(THREE, operation, workpiece);
  assert.equal(points[0].kind, 'approach');
  assert.equal(points.at(-1).kind, 'retract');
  assert.ok(points.length >= 10);
  const process = points.slice(1, -1);
  const distances = process.slice(1).map((point, i) => new THREE.Vector3(...point.position).distanceTo(new THREE.Vector3(...process[i].position)));
  assert.ok(Math.abs(Math.min(...distances) - 0.05) < 1e-9);
  for (const point of process) assert.ok(Math.abs(point.position[2] - 0.015) < 1e-9);
}});
'''


def scaffold(project, type_name, label, args, force=False):
    project = Path(project).resolve()
    if not TYPE_PATTERN.match(type_name) or type_name in RESERVED_TYPES:
        raise ValueError(f'非法或保留的工艺类型: {type_name}')
    package_id = getattr(args, 'package_id', None) or f'robim.{type_name}'
    parameters = [
        {'key': 'stepMm', 'label': '路径步距', 'unit': 'mm', 'default': 20, 'min': 1},
        {'key': 'standoffMm', 'label': '工具悬空高度', 'unit': 'mm', 'default': 5, 'min': 0},
        {'key': 'freeRoll', 'label': '允许绕工具轴自转', 'type': 'checkbox', 'default': False},
    ]
    defaults = {
        'kind': 'process', 'category': getattr(args, 'category', '工艺'), 'zone': getattr(args, 'zone', '工艺区'),
        'safeHeightMm': 100, 'pointSpeedMmS': getattr(args, 'speed', 50), 'travelSpeedMmS': getattr(args, 'travel_speed', 150),
        'tcpToleranceDeg': getattr(args, 'tcp_tolerance', 180), 'flangeTiltLimitDeg': getattr(args, 'flange_tilt', 360),
        'enforceFullPose': True,
    }
    staging = Path(args.output).resolve() if getattr(args, 'output', None) else project / 'resources/packages/process-package' / package_id
    if staging.exists():
        if not force:
            raise ValueError(f'工艺包目录已存在: {staging}；如需覆盖请加 --force')
        import shutil
        shutil.rmtree(staging)
    staging.mkdir(parents=True, exist_ok=True)
    (staging / 'path.mjs').write_text(path_module(type_name, label, type_name), encoding='utf-8')
    (staging / 'path.test.mjs').write_text(test_module_standalone(type_name), encoding='utf-8')
    manifest = build_manifest(
        staging, 'process-package', package_id, label, version=getattr(args, 'version', '1.0.0'),
        entry='path.mjs', runtimeType=type_name, description=f'{label}工艺路径生成与全姿态规划',
        category=defaults['category'], defaults=defaults,
        poseConstraints={'workingAxis': '+Z', 'referenceFrame': 'surface-normal', 'lockRoll': True,
                         'tcpToleranceDeg': defaults['tcpToleranceDeg'], 'flangeTiltLimitDeg': defaults['flangeTiltLimitDeg']},
        parameters=parameters,
        requiredCapabilities=['process-strategy-registry', 'full-pose-ik', 'dynamic-esm-plugins'],
        dependencies=[],
        verification={'geometryTest': f'node --test path.test.mjs', 'browserPlayback': 'pending'},
    )
    (staging / MANIFEST_NAME).write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    verify_package_files(staging, manifest)
    zip_path = None
    if getattr(args, 'zip', None):
        zip_path = Path(args.zip).resolve()
        zip_path.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(zip_path, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
            for item in manifest['files'] + [{'path': MANIFEST_NAME}]:
                archive.write(staging / item['path'], f'{package_id}/{item["path"]}')
    return staging


def main():
    parser = argparse.ArgumentParser(description='生成可插拔、免编译的工艺策略包（robim-package.json + path.mjs）')
    parser.add_argument('--project', type=Path, default=Path.cwd(), help='目标平台项目根目录，默认当前目录')
    parser.add_argument('--type', required=True, help='工艺 runtimeType 标识，如 grinding、welding、drilling')
    parser.add_argument('--label', required=True, help='工艺中文名称，如 打磨、焊接、钻孔')
    parser.add_argument('--package-id', help='全局包 ID，默认 robim.<type>')
    parser.add_argument('--version', default='1.0.0')
    parser.add_argument('--output', type=Path, help='仅导出到独立目录（不安装到项目）')
    parser.add_argument('--zip', type=Path, help='同时打包为可分享的 .zip 文件')
    parser.add_argument('--category', default='工艺')
    parser.add_argument('--zone', default='工艺区')
    parser.add_argument('--speed', type=float, default=50)
    parser.add_argument('--travel-speed', type=float, default=150)
    parser.add_argument('--tcp-tolerance', type=float, default=180)
    parser.add_argument('--flange-tilt', type=float, default=360)
    parser.add_argument('--force', action='store_true')
    args = parser.parse_args()
    created = scaffold(args.project, args.type, args.label, args, args.force)
    print(f'已生成并安装工艺包: {created}')
    print(f'1. 在 {created}/path.mjs 中实现真实工艺算法（输出坐标单位：米）')
    print(f'2. 修改后同步更新 robim-package.json 的 files 哈希（或重新运行脚手架 --force）并递增 version')
    print('3. 刷新平台页面即可在工艺配置与仿真中使用，无需重新构建母板')


if __name__ == '__main__':
    main()
