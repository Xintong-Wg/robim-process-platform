import argparse
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))

from make_proposal import make_proposal
from package_project import package_project
from platform_bundle import extract_archive, read_json, write_json
from validate_project import validate_project


SCENARIO = '''
import fs from 'node:fs';
import { emptyProcess } from './src/processSimulation.js';
import { dispatchWorkflow } from './src/workflowLibrary.js';
import { handlingGantryParameters } from './parametricHandlingGantry.js';
const assets = JSON.parse(fs.readFileSync('resources/assets.json', 'utf8'));
const asset = assets.find(item => item.id === 'parametric-handling-gantry');
if (!asset) throw new Error('缺少参数化桁架资源');
const defaults = asset.metadata?.instanceDefaults || {};
const instance = { ...defaults, id: 'acceptance-gantry', assetId: asset.id, name: '母版验收桁架',
  parentId: null, position: [0,0,0], rotation: [0,0,0], parameters: handlingGantryParameters(),
  jointValues: defaults.jointValues || {}, state: 'idle' };
const part = { id: 'acceptance-part', name: '验收工件', position: [1,1,0], rotation: [0,0,0],
  thickness: .01, size: [.1,.1], contours: [] };
const workflow = { id: 'acceptance-waiting', name: '母版等待工艺验收', version: 1, loopWorkpieces: false,
  nodes: [{id:'wait',type:'workflow',position:{x:80,y:80},data:{type:'waiting',runtimeType:'waiting',
    label:'等待点',name:'等待点',robotKey:`${instance.id}:${asset.urdfSystems.systems[0].id}`,
    tcpToolId: instance.tcpTools?.[0]?.id || '', parameters:{safeHeightMm:300}}}], edges: [] };
const filename = fs.readdirSync('resources/scenes').find(name => name.endsWith('.json'));
const original = JSON.parse(fs.readFileSync(`resources/scenes/${filename}`, 'utf8'));
const scene = { ...original, instances:[instance], process:{...emptyProcess(),
  tasks:[{id:'acceptance-task',name:'验收任务',workpieceIds:[part.id]}],workpieces:[part]} };
const applied = dispatchWorkflow(scene,assets,workflow,{taskId:'acceptance-task',workpieceIds:[part.id]});
fs.writeFileSync(`resources/scenes/${filename}`,JSON.stringify(applied,null,2));
fs.mkdirSync('resources/workflows/versions/acceptance-waiting',{recursive:true});
fs.writeFileSync('resources/workflows/acceptance-waiting.json',JSON.stringify(workflow));
fs.writeFileSync('resources/workflows/versions/acceptance-waiting/1.json',JSON.stringify(workflow));
console.log(JSON.stringify({sceneId:scene.id,workflowId:workflow.id,tcp:instance.tcpTools?.[0]||null}));
'''


def smoke(project, output):
    project, output = Path(project).resolve(), Path(output).resolve()
    requirements = read_json(project / 'delivery/requirements.json', {})
    if requirements.get('projectName') != 'Skill母版隔离验收':
        raise ValueError('该验收只允许在名为 Skill母版隔离验收 的独立测试项目运行')
    result = subprocess.run(['node', '--input-type=module', '-e', SCENARIO], cwd=project,
                            capture_output=True, text=True, encoding='utf-8', check=True)
    scenario = json.loads(result.stdout)
    requirements.update(objective='验证母版能生成独立平台、保存工艺配置、输出方案和裁剪交付包；不是客户工艺方案',
        processDefinition={'name': '等待点验收样例', 'steps': ['桁架等待点'],
                           'acceptance': ['平台能加载场景并保留工艺配置'], 'constraints': ['不宣称运动轨迹已验证']},
        tcpDefinition={'workingAxis': '-Z', 'referenceFrame': 'world', 'targetOrientation': '工具工作轴向世界 -Z；仅作样例定义',
                       'sourceTcp': scenario['tcp']},
        confirmation={'status': 'confirmed', 'missing': [], 'evidence': ['本验收脚本明确的测试用工艺和 TCP 定义，非客户确认']})
    write_json(project / 'delivery/requirements.json', requirements)
    python = project / '.venv' / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
    environment = {**os.environ, 'SCENE_SKIP_SEED': '1', 'SCENE_LIBRARY_PATH': str(project / 'resources')}
    log_path = project / 'delivery/startup.log'
    with log_path.open('w', encoding='utf-8') as log:
        backend = subprocess.Popen([str(python), '-m', 'uvicorn', 'server.app:app', '--host', '127.0.0.1', '--port', '4192'],
                                   cwd=project, env=environment, stdout=log, stderr=log)
        try:
            deadline = time.monotonic() + 30
            while True:
                try:
                    with urllib.request.urlopen('http://127.0.0.1:4192/api/bootstrap', timeout=3) as response:
                        bootstrap = json.load(response)
                    break
                except OSError:
                    if time.monotonic() > deadline or backend.poll() is not None:
                        raise RuntimeError('独立平台启动失败')
                    time.sleep(.2)
            if scenario['sceneId'] not in {scene['id'] for scene in bootstrap['scenes']}:
                raise RuntimeError('加载的资源不是当前验收项目')
            with urllib.request.urlopen('http://127.0.0.1:4192/', timeout=3) as response:
                if b'<html' not in response.read():
                    raise RuntimeError('生产前端未加载')
            write_json(project / 'delivery/startup-evidence.json', {'status': 'pass', 'scenario': scenario,
                       'sceneCount': len(bootstrap['scenes']), 'assetCount': len(bootstrap['assets']), 'frontend': 'HTTP 200'})
        finally:
            backend.terminate()
            backend.wait(timeout=10)
    verification = read_json(project / 'delivery/verification.json')
    verification['checks'][0] = {'name': '独立平台启动及场景配置加载', 'status': 'pass',
                                  'result': 'API 与生产前端返回成功，加载本项目场景',
                                  'evidence': ['delivery/startup-evidence.json']}
    write_json(project / 'delivery/verification.json', verification)
    validation = validate_project(project)
    if validation['errors']:
        raise RuntimeError(str(validation['errors']))
    make_proposal(project)
    package_project(project, output)
    unpacked = output.parent / 'unpacked'
    if unpacked.exists():
        raise ValueError('验收解包目录已存在，请使用新的输出目录')
    extract_archive(output, unpacked)
    unpacked_result = validate_project(unpacked)
    if unpacked_result['errors']:
        raise RuntimeError(str(unpacked_result['errors']))
    package_manifest = read_json(unpacked / 'delivery/package-manifest.json')
    if package_manifest['assetIds'] != ['parametric-handling-gantry'] or package_manifest['workflowIds'] != ['acceptance-waiting']:
        raise RuntimeError('交付包没有裁剪无关资源')
    print(json.dumps({'status': 'pass', 'package': str(output), 'sceneId': scenario['sceneId'],
                      'assetIds': package_manifest['assetIds'], 'workflowIds': package_manifest['workflowIds'],
                      'motionVerification': 'not_run'}, ensure_ascii=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='在已安装依赖的母版验收副本中验证生成与交付链路')
    parser.add_argument('--project', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    smoke(args.project, args.output)
