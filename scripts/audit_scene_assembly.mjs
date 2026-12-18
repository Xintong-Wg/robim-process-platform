import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';
import { pathToFileURL } from 'node:url';

// Same metres/radians/ZYX and parent-relative transforms as src/scene.js.
export async function auditProject(project, sceneIds = []) {
  project = path.resolve(project);
  const require = createRequire(path.join(project, 'package.json'));
  const THREE = require('three');
  const { DOMParser } = require('@xmldom/xmldom');
  const { STLLoader } = await import(pathToFileURL(require.resolve('three/addons/loaders/STLLoader.js')));
  const read = file => JSON.parse(fs.readFileSync(path.join(project, file), 'utf8').replace(/^\uFEFF/, ''));
  const assets = new Map(read('resources/assets.json').map(a => [a.id, a]));
  const requirements = read('delivery/requirements.json');
  const contracts = requirements.assetModeling?.sceneAssembly || [];
  const errors = [], measurements = [];
  const vec = values => new THREE.Vector3(...values);
  const children = (node, tag) => Array.from(node?.childNodes || []).filter(n => n.nodeType === 1 && n.tagName === tag);
  const child = (node, tag) => children(node, tag)[0];
  const numbers = (node, key, fallback) => node?.getAttribute(key)?.trim().split(/\s+/).filter(Boolean).map(Number) || fallback;
  function pose(object, position = [0, 0, 0], rotation = [0, 0, 0]) {
    if (![...position, ...rotation].every(Number.isFinite)) throw new Error('non-finite pose');
    object.position.set(...position); object.rotation.set(...rotation, 'ZYX');
  }
  const meshCache = new Map();
  function meshGeometry(asset, uri) {
    const candidate = uri.replace(/^package:\/\/[^/]+\//, '').replaceAll('\\', '/');
    const name = asset.files.find(f => f === candidate) || asset.files.find(f => path.basename(f) === path.basename(candidate));
    if (!name || !/\.stl$/i.test(name)) throw new Error(`unsupported/missing STL: ${asset.id}/${uri}`);
    const file = path.join(project, 'resources/assets', asset.id, name);
    if (!meshCache.has(file)) {
      const buffer = fs.readFileSync(file);
      meshCache.set(file, new STLLoader().parse(buffer.buffer.slice(buffer.byteOffset, buffer.byteOffset + buffer.byteLength)));
    }
    return meshCache.get(file);
  }
  async function load(instance) {
    const asset = assets.get(instance.assetId);
    if (!asset) throw new Error(`asset missing: ${instance.assetId}`);
    const group = new THREE.Group(), links = new Map(), joints = new Map(), meshes = [];
    let source;
    const parametric = {
      'parametric-handling-gantry': ['parametricHandlingGantry.js', 'handlingGantryUrdf'],
      'parametric-gantry-rail': ['parametricGantry.js', 'gantryUrdf'],
      'parametric-elevated-rail': ['parametricRail.js', 'railUrdf'],
    }[asset.id];
    if (parametric) {
      const module = await import(pathToFileURL(path.join(project, parametric[0])));
      source = module[parametric[1]](instance.parameters);
    } else if (asset.urdf) source = fs.readFileSync(path.join(project, 'resources/assets', asset.id, asset.urdf), 'utf8');
    if (!source) {
      links.set('body', group);
      const file = asset.files?.find(f => /\.stl$/i.test(f));
      if (!file) throw new Error(`no physical geometry: ${asset.id}`);
      const mesh = new THREE.Mesh(meshGeometry(asset, file));
      mesh.scale.setScalar(asset.unit === 'mm' ? 0.001 : 1);
      group.add(mesh); meshes.push(mesh);
    } else {
      const document = new DOMParser().parseFromString(source, 'text/xml');
      for (const link of children(document.documentElement, 'link')) {
        const object = new THREE.Group(); links.set(link.getAttribute('name'), object);
        for (const visual of children(link, 'visual')) {
          const geometry = child(visual, 'geometry'), box = child(geometry, 'box'), meshNode = child(geometry, 'mesh');
          if (!box && !meshNode) throw new Error(`unsupported visual in ${asset.id}`);
          const mesh = new THREE.Mesh(box ? new THREE.BoxGeometry(...numbers(box, 'size', [])) : meshGeometry(asset, meshNode.getAttribute('filename')));
          if (meshNode) mesh.scale.set(...numbers(meshNode, 'scale', [1, 1, 1]));
          const origin = child(visual, 'origin');
          pose(mesh, numbers(origin, 'xyz', [0, 0, 0]), numbers(origin, 'rpy', [0, 0, 0]));
          object.add(mesh); meshes.push(mesh);
        }
      }
      const attached = new Set();
      for (const joint of children(document.documentElement, 'joint')) {
        const name = joint.getAttribute('name'), type = joint.getAttribute('type');
        const parentName = child(joint, 'parent')?.getAttribute('link'), childName = child(joint, 'child')?.getAttribute('link');
        if (!links.has(parentName) || !links.has(childName) || attached.has(childName)) throw new Error(`bad joint: ${name}`);
        const mount = new THREE.Group(), motion = new THREE.Group(), origin = child(joint, 'origin');
        const base = numbers(origin, 'xyz', [0, 0, 0]), offset = instance.linkOffsets?.[childName] || [0, 0, 0];
        pose(mount, base.map((v, i) => v + offset[i]), numbers(origin, 'rpy', [0, 0, 0]));
        mount.quaternion.multiply(new THREE.Quaternion().setFromEuler(new THREE.Euler(...(instance.linkRotations?.[childName] || [0, 0, 0]), 'ZYX')));
        const axis = vec(numbers(child(joint, 'axis'), 'xyz', [1, 0, 0])).normalize();
        const limit = child(joint, 'limit');
        const info = { type, axis, motion, lower: Number(limit?.getAttribute('lower')), upper: Number(limit?.getAttribute('upper')) };
        if (type !== 'fixed') {
          const value = instance.jointValues?.[name] ?? 0;
          if (!Number.isFinite(value) || (type !== 'continuous' && limit && (value < info.lower - 1e-8 || value > info.upper + 1e-8))) throw new Error(`joint out of limits: ${name}=${value}`);
          if (type === 'prismatic') motion.position.copy(axis).multiplyScalar(value);
          else motion.quaternion.setFromAxisAngle(axis, value);
        }
        links.get(parentName).add(mount); mount.add(motion); motion.add(links.get(childName));
        attached.add(childName); joints.set(name, info);
      }
      const roots = [...links.keys()].filter(k => !attached.has(k));
      if (roots.length !== 1) throw new Error(`invalid URDF root: ${asset.id}`);
      group.add(links.get(roots[0]));
    }
    for (const name of Object.keys(instance.jointValues || {})) if (!joints.has(name)) throw new Error(`unknown axis value: ${instance.id}/${name}`);
    pose(group, instance.position, instance.rotation);
    return { group, links, joints, meshes, asset, instance };
  }
  const bounds = (loaded, linkName) => {
    const result = new THREE.Box3();
    for (const mesh of loaded.meshes) {
      if (linkName && mesh.parent !== loaded.links.get(linkName)) continue;
      mesh.updateWorldMatrix(true, false);
      result.union(new THREE.Box3().setFromObject(mesh, true));
    }
    return result;
  };
  const selected = new Set();
  for (const filename of fs.readdirSync(path.join(project, 'resources/scenes')).filter(f => f.endsWith('.json'))) {
    const scene = read(`resources/scenes/${filename}`);
    if (sceneIds.length && !sceneIds.includes(scene.id)) continue;
    selected.add(scene.id);
    const fail = message => errors.push(`${scene.id}: ${message}`);
    const config = contracts.find(c => c.sceneId === scene.id);
    if (!config) { fail('missing assetModeling.sceneAssembly contract'); continue; }
    const floorZ = config.floorZ, tolerance = 0.001;
    if (!Number.isFinite(floorZ)) { fail('floorZ must be metres'); continue; }
    const workpieces = new Set((scene.process?.workpieces || []).map(w => w.instanceId));
    const loaded = new Map();
    for (const instance of scene.instances || []) {
      if (instance.assetId === 'builtin-marker-zone') continue;
      try { loaded.set(instance.id, await load(instance)); } catch (error) { fail(`${instance.id}: ${error.message}`); }
    }
    for (const [id, item] of loaded) {
      const parent = loaded.get(item.instance.parentId);
      if (item.instance.parentId && !parent) { fail(`${id}: missing physical parent`); continue; }
      const target = item.instance.parentLink ? parent?.links.get(item.instance.parentLink) : parent?.group;
      if (parent && !target) { fail(`${id}: missing parentLink ${item.instance.parentLink}`); continue; }
      // Detect ancestor cycles before Three.js parenting.
      let ancestor = parent, visited = new Set([id]);
      while (ancestor && !visited.has(ancestor.instance.id)) { visited.add(ancestor.instance.id); ancestor = loaded.get(ancestor.instance.parentId); }
      if (ancestor) { fail(`${id}: parent cycle`); continue; }
      if (target) target.add(item.group);
    }
    for (const [id, item] of loaded) {
      if (workpieces.has(id)) continue;
      const box = bounds(item);
      measurements.push({ sceneId: scene.id, instanceId: id, min: box.min.toArray(), max: box.max.toArray() });
      if (!item.instance.parentId && Math.abs(box.min.z - floorZ) > tolerance) fail(`${id}: floor gap ${(box.min.z - floorZ).toFixed(6)} m`);
      if (box.min.z < floorZ - tolerance) fail(`${id}: geometry below floor`);
    }
    for (const support of config.supports || []) {
      const upper = loaded.get(support.instanceId), lower = loaded.get(support.supportId);
      if (!upper || !lower || upper.instance.parentId !== lower.instance.id) { fail('invalid support parent'); continue; }
      const lowerLink = support.supportLink || upper.instance.parentLink;
      if (lowerLink && !lower.links.has(lowerLink)) { fail('invalid support link'); continue; }
      const a = bounds(upper, support.baseLink), b = bounds(lower, lowerLink);
      if (Math.abs(a.min.z - b.max.z) > tolerance || a.max.x < b.min.x || a.min.x > b.max.x || a.max.y < b.min.y || a.min.y > b.max.y) fail(`${support.instanceId}: unsupported base`);
    }
    const toolIds = new Set((requirements.assetModeling?.toolExtractions || []).map(t => t.assetId));
    for (const [id, item] of loaded) if (toolIds.has(item.asset.id) && !(config.toolMounts || []).some(m => m.toolInstanceId === id)) fail(`${id}: missing tool mating frames`);
    for (const mount of config.toolMounts || []) {
      const tool = loaded.get(mount.toolInstanceId), robot = loaded.get(mount.robotInstanceId);
      const flange = robot?.links.get(mount.flangeLink);
      if (!tool || !flange || tool.instance.parentId !== mount.robotInstanceId || tool.instance.parentLink !== mount.flangeLink) { fail('tool must be parented to real flange link'); continue; }
      try {
        flange.updateWorldMatrix(true, false); tool.group.updateWorldMatrix(true, false);
        const gap = vec(mount.flangePoint).applyMatrix4(flange.matrixWorld).distanceTo(vec(mount.toolPoint).applyMatrix4(tool.group.matrixWorld));
        const dot = vec(mount.flangeNormal).normalize().transformDirection(flange.matrixWorld).dot(vec(mount.toolNormal).normalize().transformDirection(tool.group.matrixWorld));
        measurements.push({ sceneId: scene.id, toolInstanceId: mount.toolInstanceId, mountGapM: gap, normalDot: dot });
        if (!Number.isFinite(gap) || !Number.isFinite(dot) || gap > tolerance || dot > -Math.cos(Math.PI / 180)) fail(`${mount.toolInstanceId}: mating gap=${gap.toFixed(6)} m, opposing-normal dot=${dot.toFixed(6)}`);
        for (const tcp of tool.instance.tcpTools || []) if (!tool.links.has(tcp.link)) fail(`${mount.toolInstanceId}: invalid TCP link ${tcp.link}`);
      } catch (error) { fail(`invalid mating frames: ${error.message}`); }
    }
    for (const axis of config.externalAxes || []) {
      const item = loaded.get(axis.instanceId), active = [...(item?.joints || [])].filter(([, j]) => j.type !== 'fixed');
      if (!item || active.length !== axis.axisCount || axis.jointNames?.length !== active.length || active.some(([n]) => !axis.jointNames.includes(n))) { fail(`${axis.instanceId}: external axis count/names mismatch`); continue; }
      for (const [name, joint] of active) if (!Object.hasOwn(item.instance.jointValues || {}, name) || !['prismatic', 'revolute', 'continuous'].includes(joint.type) || joint.axis.length() < 0.99 || !Number.isFinite(joint.lower) || !Number.isFinite(joint.upper) || joint.lower >= joint.upper) fail(`${axis.instanceId}/${name}: external axis needs value, direction and limits`);
    }
    for (const [id, item] of loaded) if ((item.asset.kind || /地轨|桁架|龙门|变位机|外部轴/.test(item.asset.name || '')) && !(config.externalAxes || []).some(a => a.instanceId === id)) fail(`${id}: missing external-axis declaration`);
    for (const [id, item] of loaded) if ([...item.joints.values()].filter(j => j.type === 'revolute').length >= 6 && item.instance.parentId && !(config.supports || []).some(s => s.instanceId === id)) fail(`${id}: elevated robot requires a declared support contact`);
  }
  if (!selected.size || sceneIds.some(id => !selected.has(id))) errors.push('No scenes found or a requested scene ID is missing');
  return { schemaVersion: 1, status: errors.length ? 'fail' : 'pass', scope: 'Numerical assembly at saved joint values; not collision, IK, or visual acceptance', errors, measurements };
}

if (process.argv[1] && import.meta.url === pathToFileURL(path.resolve(process.argv[1])).href) {
  const args = process.argv.slice(2), project = args[args.indexOf('--project') + 1];
  try {
    const report = await auditProject(project, args.flatMap((v, i) => v === '--scene-id' ? [args[i + 1]] : []));
    fs.mkdirSync(path.join(project, 'delivery'), { recursive: true });
    fs.writeFileSync(path.join(project, 'delivery/assembly-validation.json'), JSON.stringify(report, null, 2));
    console.log(`${report.status}: ${report.errors.slice(0, 12).join('; ')}`);
    process.exitCode = report.errors.length ? 1 : 0;
  } catch (error) {
    if (project) {
      fs.mkdirSync(path.join(project, 'delivery'), { recursive: true });
      fs.writeFileSync(path.join(project, 'delivery/assembly-validation.json'), JSON.stringify({ status: 'fail', errors: [error.message] }));
    }
    console.error(error.message); process.exitCode = 1;
  }
}
