import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import test from 'node:test';
import { auditProject } from '../scripts/audit_scene_assembly.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
function fixture() {
  const project = fs.mkdtempSync(path.join(here, 'assembly-fixture-'));
  const write = (name, value) => {
    const file = path.join(project, name); fs.mkdirSync(path.dirname(file), { recursive: true });
    fs.writeFileSync(file, typeof value === 'string' ? value : JSON.stringify(value));
  };
  const box = (name, size, z) => `<link name="${name}"><visual><origin xyz="0 0 ${z}"/><geometry><box size="${size}"/></geometry></visual></link>`;
  const assets = ['pedestal', 'robot', 'tool', 'axis'].map(id => ({ id, name: id, urdf: 'model.urdf', files: ['model.urdf'] }));
  write('resources/assets.json', assets); write('package.json', '{"type":"module"}');
  write('resources/assets/pedestal/model.urdf', `<robot>${box('body', '1 1 .2', .1)}</robot>`);
  write('resources/assets/robot/model.urdf', `<robot>${box('base', '.3 .3 .1', .05)}<link name="flange"/><joint name="j1" type="revolute"><parent link="base"/><child link="flange"/><origin xyz="0 0 .2"/><axis xyz="0 0 1"/><limit lower="-3" upper="3"/></joint></robot>`);
  write('resources/assets/tool/model.urdf', `<robot>${box('body', '.05 .05 .1', .05)}</robot>`);
  write('resources/assets/axis/model.urdf', `<robot>${box('base', '.2 .2 .1', .05)}${box('carriage', '.1 .1 .1', 0)}<joint name="e1" type="prismatic"><parent link="base"/><child link="carriage"/><origin xyz="0 0 .2"/><axis xyz="1 0 0"/><limit lower="0" upper="1"/></joint></robot>`);
  const instance = (id, parentId = null, parentLink = null, position = [0, 0, 0]) => ({ id, assetId: id, parentId, parentLink, position, rotation: [0, 0, 0], jointValues: {} });
  const scene = { id: 'test', instances: [instance('pedestal'), instance('robot', 'pedestal', 'body', [0, 0, .2]), instance('tool', 'robot', 'flange'), { ...instance('axis', null, null, [2, 0, 0]), jointValues: { e1: .3 } }] };
  const config = { sceneId: 'test', floorZ: 0, supports: [{ instanceId: 'robot', supportId: 'pedestal' }], toolMounts: [{ toolInstanceId: 'tool', robotInstanceId: 'robot', flangeLink: 'flange', flangePoint: [0, 0, 0], flangeNormal: [0, 0, 1], toolPoint: [0, 0, 0], toolNormal: [0, 0, -1] }], externalAxes: [{ instanceId: 'axis', axisCount: 1, jointNames: ['e1'] }] };
  const requirements = { assetModeling: { toolExtractions: [{ assetId: 'tool' }], sceneAssembly: [config] } };
  const save = () => { write('resources/scenes/test.json', scene); write('delivery/requirements.json', requirements); };
  save();
  return { project, scene, config, save, cleanup: () => fs.rmSync(project, { recursive: true, force: true }) };
}

async function check(mutate, expected) {
  const f = fixture();
  try {
    mutate(f); f.save(); const report = await auditProject(f.project);
    if (expected) { assert.equal(report.status, 'fail'); assert.match(report.errors.join('\n'), expected); }
    else assert.deepEqual(report.errors, []);
  } finally { f.cleanup(); }
}

test('valid assembly includes elevated supported robot and 1-axis carriage', () => check(() => {}));
test('rejects the original zero-rotation sideways tool mistake', () => check(f => { f.scene.instances[2].rotation = [Math.PI / 2, 0, 0]; }, /mating gap/));
test('rejects tool installation gap', () => check(f => { f.scene.instances[2].position[2] = .02; }, /mating gap/));
test('rejects a floating pedestal', () => check(f => { f.scene.instances[0].position[2] = .2; }, /floor gap/));
test('rejects missing robot support contact', () => check(f => { f.scene.instances[1].position[2] = .4; }, /unsupported base/));
test('rejects missing flange link rather than falling back to robot root', () => check(f => { f.scene.instances[2].parentLink = 'missing'; }, /missing parentLink/));
test('rejects external axis count mismatch', () => check(f => { f.config.externalAxes[0].axisCount = 2; }, /axis count/));
test('rejects unmodelled axis values', () => check(f => { f.scene.instances[3].jointValues.e2 = 0; }, /unknown axis/));
test('requires explicit external axis value even when zero is valid', () => check(f => { f.scene.instances[3].jointValues = {}; }, /needs value/));
test('rejects external axis out of limits', () => check(f => { f.scene.instances[3].jointValues.e1 = 1.1; }, /out of limits/));
test('checks TCP against actual loaded links', () => check(f => { f.scene.instances[2].tcpTools = [{ link: 'tool' }]; }, /invalid TCP link/));
test('rejects missing mating definition', () => check(f => { f.config.toolMounts = []; }, /missing tool mating/));
test('tool remains assembled after moving a robot joint', () => check(f => { f.scene.instances[1].jointValues.j1 = .9; }));
