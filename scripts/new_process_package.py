import argparse
import json
import re
from pathlib import Path


TYPE_PATTERN = re.compile(r'^[a-z][a-z0-9_-]{0,31}$')
RESERVED_TYPES = {'handling', 'cutting', 'camera', 'waiting', 'home', 'decision'}


def path_module(type_name, label):
    return f'''import * as THREE from 'three';

const finite = value => Number.isFinite(Number(value)) ? Number(value) : 0;

function surfaceNormalQuaternion(normal = [0, 0, 1], tangent = [1, 0, 0], freeRoll = false) {{
  const z = new THREE.Vector3(...normal).normalize();
  if (freeRoll) {{
    const reference = Math.abs(z.z) > 0.99 ? new THREE.Vector3(1, 0, 0) : new THREE.Vector3(0, 0, 1);
    const x = reference.clone().projectOnPlane(z).normalize();
    const y = z.clone().cross(x);
    return new THREE.Quaternion().setFromRotationMatrix(new THREE.Matrix4().makeBasis(x, y, z)).toArray();
  }}
  const x = new THREE.Vector3(...tangent).projectOnPlane(z).normalize();
  const y = z.clone().cross(x);
  return new THREE.Quaternion().setFromRotationMatrix(new THREE.Matrix4().makeBasis(x, y, z)).toArray();
}}

export function generate{type_name[0].upper() + type_name[1:]}Path(operation, workpiece) {{
  if (!workpiece) throw new Error('{label}工序需要选择工件');
  const origin = new THREE.Vector3(...(workpiece.position || [0, 0, 0]));
  const rotation = new THREE.Euler(...(workpiece.rotation || [0, 0, 0]), 'ZYX');
  const size = (workpiece.size?.length ? workpiece.size : [0.4, 0.3]).map(value => Math.max(0.01, finite(value)));
  const thickness = Math.max(0, finite(workpiece.thickness));
  const step = Math.max(0.005, finite(operation.stepMm ?? 20) / 1000);
  const standoff = Math.max(0, finite(operation.standoffMm ?? 5) / 1000);
  const safe = Math.max(0.01, finite(operation.safeHeightMm ?? 100) / 1000);
  const normal = new THREE.Vector3(0, 0, 1).applyEuler(rotation);
  const tangent = new THREE.Vector3(1, 0, 0).applyEuler(rotation);
  const tcpQuaternion = surfaceNormalQuaternion(normal.toArray(), tangent.toArray(), operation.freeRoll === true);
  const rows = Math.max(2, Math.ceil(size[1] / step) + 1);
  const processPoints = [];
  for (let row = 0; row < rows; row++) {{
    const localY = rows === 1 ? 0 : -size[1] / 2 + (size[1] * row) / (rows - 1);
    const xs = row % 2 === 0 ? [-size[0] / 2, size[0] / 2] : [size[0] / 2, -size[0] / 2];
    for (const localX of xs) {{
      const point = new THREE.Vector3(localX, localY, thickness + standoff).applyEuler(rotation).add(origin);
      processPoints.push({{ kind: '{type_name}', position: point.toArray(), tcpQuaternion, freeRoll: operation.freeRoll === true }});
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
'''


def index_module(type_name, label, args):
    parameters = [
        {'key': 'stepMm', 'label': '路径步距', 'unit': 'mm', 'default': 20, 'min': 1},
        {'key': 'standoffMm', 'label': '工具悬空高度', 'unit': 'mm', 'default': 5, 'min': 0},
        {'key': 'freeRoll', 'label': '允许绕工具轴自转', 'type': 'checkbox', 'default': False},
    ]
    pose_constraints = {
        'workingAxis': '+Z',
        'referenceFrame': 'workpiece-normal',
        'lockRoll': False,
        'tcpToleranceDeg': args.tcp_tolerance,
        'flangeTiltLimitDeg': args.flange_tilt,
    }
    defaults = {
        'kind': 'process',
        'category': args.category,
        'zone': args.zone,
        'safeHeightMm': 100,
        'pointSpeedMmS': args.speed,
        'travelSpeedMmS': args.travel_speed,
        'tcpToleranceDeg': args.tcp_tolerance,
        'flangeTiltLimitDeg': args.flange_tilt,
        'enforceFullPose': True,
    }
    return f'''import {{ registerProcessStrategy }} from '../../processStrategyRegistry.js';
import {{ generate{type_name[0].upper() + type_name[1:]}Path }} from './path.js';

export const {type_name.upper().replace('-', '_')}_PARAMETERS = {json.dumps(parameters, ensure_ascii=False, indent=2)};

registerProcessStrategy({{
  type: {json.dumps(type_name)},
  label: {json.dumps(label, ensure_ascii=False)},
  description: {json.dumps(f'{label}工艺路径生成与全姿态规划', ensure_ascii=False)},
  category: {json.dumps(args.category, ensure_ascii=False)},
  defaults: {json.dumps(defaults, ensure_ascii=False, indent=2)},
  poseConstraints: {json.dumps(pose_constraints, ensure_ascii=False, indent=2)},
  parameters: {type_name.upper().replace('-', '_')}_PARAMETERS,
  generate: (operation, workpiece) => generate{type_name[0].upper() + type_name[1:]}Path(operation, workpiece),
}});
'''


def test_module(type_name, label, args):
    component = type_name[0].upper() + type_name[1:]
    return f'''import assert from 'node:assert/strict';
import test from 'node:test';
import * as THREE from 'three';
import {{ getProcessStrategy, solvePositionIK }} from '../../processSimulation.js';
import '../../processPackages/index.js';
import {{ generate{component}Path }} from './path.js';

const workpiece = {{ id: 'plate', name: '钢板', position: [0.4, 0.2, 0.3], rotation: [0, 0, 0], size: [0.4, 0.3], thickness: 0.01, contours: [] }};

function createXyzFixture() {{
  const root = new THREE.Group();
  const axes = [];
  let parent = root;
  for (const [name, axis] of [['x', [1, 0, 0]], ['y', [0, 1, 0]], ['z', [0, 0, 1]]]) {{
    const mount = new THREE.Group();
    const motion = new THREE.Group();
    parent.add(mount);
    mount.add(motion);
    parent = motion;
    axes.push({{ name, type: 'prismatic', axis: new THREE.Vector3(...axis), motion, lower: -2, upper: 2, value: 0 }});
  }}
  const tool = new THREE.Group();
  parent.add(tool);
  root.updateMatrixWorld(true);
  return {{ root, axes, tool }};
}}

test('{label} 第一层：纯几何路径点间距、单位和进出刀正确', () => {{
  const strategy = getProcessStrategy('{type_name}');
  assert.ok(strategy, '策略必须已注册');
  const points = generate{component}Path({{ type: '{type_name}', stepMm: 50, standoffMm: 5, safeHeightMm: 100 }}, workpiece);
  assert.equal(points[0].kind, 'approach');
  assert.equal(points.at(-1).kind, 'retract');
  assert.ok(points.length >= 10);
  const process = points.slice(1, -1);
  const distances = process.slice(1).map((point, i) => new THREE.Vector3(...point.position).distanceTo(new THREE.Vector3(...process[i].position)));
  assert.ok(Math.abs(Math.min(...distances) - 0.05) < 1e-9, `最小路径步距应为 50 mm，实际 ${{Math.min(...distances) * 1000}} mm`);
  for (const distance of distances) {{
    assert.ok(Math.abs(distance - 0.05) < 1e-9 || Math.abs(distance - 0.4) < 1e-9, ` unexpected segment ${{distance}}`);
  }}
  assert.ok(Math.abs(points[0].position[2] - process[0].position[2] - 0.1) < 1e-9);
}});

test('{label} 第二层：代表性路径点逆解可达且全姿态误差满足容差', () => {{
  const strategy = getProcessStrategy('{type_name}');
  const points = generate{component}Path({{ type: '{type_name}', stepMm: 100, standoffMm: 5, safeHeightMm: 100 }}, workpiece);
  const toleranceRad = THREE.MathUtils.degToRad(strategy.defaults.tcpToleranceDeg);
  for (const point of points) {{
    const {{ axes, tool }} = createXyzFixture();
    const q = new THREE.Quaternion().fromArray(point.tcpQuaternion || [0, 0, 0, 1]);
    const solved = solvePositionIK(axes, tool, point.position, {{
      preferredDirection: new THREE.Vector3(0, 0, 1).applyQuaternion(q).toArray(),
      preferredY: new THREE.Vector3(0, 1, 0).applyQuaternion(q).toArray(),
      tolerance: 0.0005,
    }});
    assert.ok(solved, `点位 ${{point.kind}} 应可达`);
    assert.ok(solved.error <= 0.0005);
    assert.ok(solved.angularError <= toleranceRad, `姿态误差 ${{solved.angularError}} 超过容差 ${{toleranceRad}}`);
  }}
}});
'''


def plugin_module(type_name, label, args):
    parameters = [
        {'key': 'safeHeightMm', 'label': '安全高度', 'unit': 'mm', 'default': 100, 'min': 1},
        {'key': 'stepMm', 'label': '路径步距', 'unit': 'mm', 'default': 20, 'min': 1},
        {'key': 'standoffMm', 'label': '工具悬空高度', 'unit': 'mm', 'default': 5, 'min': 0},
        {'key': 'freeRoll', 'label': '允许绕工具轴自转', 'type': 'checkbox', 'default': False},
        {'key': 'pointSpeedMmS', 'label': '工艺速度', 'unit': 'mm/s', 'default': args.speed, 'min': 0.1},
        {'key': 'travelSpeedMmS', 'label': '过渡速度', 'unit': 'mm/s', 'default': args.travel_speed, 'min': 0.1},
        {'key': 'tcpToleranceDeg', 'label': 'TCP 工艺目标姿态允许误差', 'unit': '°', 'default': args.tcp_tolerance, 'min': 0.1, 'max': 180},
        {'key': 'flangeReferenceAngleDeg', 'label': '法兰 +Z 与世界 −Z 的目标夹角', 'unit': '°', 'default': 0, 'min': 0, 'max': 180},
        {'key': 'flangeTiltLimitDeg', 'label': '法兰目标夹角允许偏差', 'unit': '°', 'default': args.flange_tilt, 'min': 0, 'max': 360},
        {'key': 'useExternalAxes', 'label': '启用外部轴', 'unit': '', 'default': False},
    ]
    return 'SKILL = ' + repr({
        'type': type_name,
        'runtimeType': type_name,
        'label': label,
        'description': f'{label}工艺路径生成与规划',
        'category': args.category,
        'parameters': parameters,
    }) + '\n'


def scaffold(project, type_name, label, args, force=False):
    project = Path(project).resolve()
    if not TYPE_PATTERN.match(type_name) or type_name in RESERVED_TYPES:
        raise ValueError(f'非法或保留的工艺类型: {type_name}')
    if not (project / 'src/processStrategyRegistry.js').is_file():
        raise ValueError(f'{project} 不是已接入工艺策略注册表的平台项目')
    package_dir = project / 'src/processPackages' / type_name
    plugin_path = project / 'server/skills' / f'{type_name}.py'
    if not force and (package_dir.exists() or plugin_path.exists()):
        raise ValueError(f'工艺包 {type_name} 已存在；如需覆盖请加 --force')
    package_dir.mkdir(parents=True, exist_ok=True)
    plugin_path.parent.mkdir(parents=True, exist_ok=True)
    (package_dir / 'path.js').write_text(path_module(type_name, label), encoding='utf-8')
    (package_dir / 'index.js').write_text(index_module(type_name, label, args), encoding='utf-8')
    (package_dir / f'{type_name}.test.js').write_text(test_module(type_name, label, args), encoding='utf-8')
    (package_dir / 'process-package.json').write_text(json.dumps({
        'schemaVersion': 1,
        'type': type_name,
        'label': label,
        'category': args.category,
        'runtimeType': type_name,
        'poseConstraints': {
            'workingAxis': '+Z',
            'referenceFrame': 'workpiece-normal',
            'tcpToleranceDeg': args.tcp_tolerance,
            'flangeTiltLimitDeg': args.flange_tilt,
        },
        'verification': {
            'geometryTest': f'node --test src/processPackages/{type_name}/{type_name}.test.js',
            'kinematicsTest': f'node --test src/processPackages/{type_name}/{type_name}.test.js',
            'browserPlayback': 'pending',
        },
    }, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    plugin_path.write_text(plugin_module(type_name, label, args), encoding='utf-8')
    barrel = project / 'src/processPackages/index.js'
    barrel.parent.mkdir(parents=True, exist_ok=True)
    existing = barrel.read_text(encoding='utf-8') if barrel.exists() else ''
    import_line = f"import './{type_name}/index.js';"
    if import_line not in existing:
        barrel.write_text(existing.rstrip() + f'\n{import_line}\n', encoding='utf-8')
    return package_dir


def main():
    parser = argparse.ArgumentParser(description='在项目内生成新工艺策略包骨架与分层测试')
    parser.add_argument('--project', type=Path, default=Path.cwd(), help='平台项目根目录，默认当前目录')
    parser.add_argument('--type', required=True, help='工艺英文标识，如 grinding、welding、drilling')
    parser.add_argument('--label', required=True, help='工艺中文名称，如 打磨、焊接、钻孔')
    parser.add_argument('--category', default='工艺')
    parser.add_argument('--zone', default='工艺区')
    parser.add_argument('--speed', type=float, default=50)
    parser.add_argument('--travel-speed', type=float, default=150)
    parser.add_argument('--tcp-tolerance', type=float, default=5)
    parser.add_argument('--flange-tilt', type=float, default=25)
    parser.add_argument('--force', action='store_true')
    args = parser.parse_args()
    created = scaffold(args.project, args.type, args.label, args, args.force)
    print(f'已生成工艺包: {created}')
    print(f'1. 在 src/processPackages/{args.type}/path.js 中替换为真实工艺特征算法（输出单位：米）')
    print(f'2. 运行纯几何与逆解测试: node --test src/processPackages/{args.type}/{args.type}.test.js')
    print('3. 启动平台，在流程库保存版本并在浏览器中完成规划与回放验收')


if __name__ == '__main__':
    main()
