# 母版接口与实现位置

先读快照的 `README.md` 和 `docs/workflow-library.md`。母版是 React/Vite/Three.js 前端及 FastAPI 后端，`package-lock.json` 固定前端依赖，`cutting_library` 是随包的本地工艺库。不要依赖原机器的 D 盘模型目录。

## 模型导入红线

机器人、机械臂、地轨、龙门、上下料桁架及外部轴是可动结构，必须生成或复用带 link/joint/axis 的 URDF，或用参数化轴关系资源表达；不得作为单个静态 STL 导入。工作台、夹具、料框和环境才使用静态网格。原始 STEP 的部件拆分必须依据装配关节和法兰安装面，不能任意切面拆分。机器人要明确品牌型号或选型依据；末端工具从法兰处截取、配置 TCP 并截图确认。完整流程见 [模型资产与工具 TCP 导入红线](asset-ingestion.md)。

## 场景和单位

`resources/assets.json` 是设备目录，文件在 `resources/assets/<assetId>/`。`resources/scenes/<id>.json` 保存场景；`instances` 包含挂载关系、位置、旋转、轴值和 TCP，`process` 包含任务、工件、工序、流程副本和轨迹。

运行时位置用米、角度用弧度，界面多数位置输入为毫米、角度为度；`safeHeightMm` 等字段明确用毫米。欧拉姿态按现有代码的 ZYX 组合。导入 STL、STEP 与 URDF mesh 缩放分别处理，不能重复换算。

`parentId` / `parentLink` 定义场景挂载，URDF 的 parent/child 定义设备内部 link/joint 拓扑。保留二者的变换关系。只改变网格位置不等于改变关节轴原点。

## 已有能力

| 能力 | 位置 |
| --- | --- |
| STEP 网格转换 | `server/convert_step.py`、`POST /api/simplify/convert-step` |
| 网格减面 | `src/simplifyGeometry.js`、`server/simplify_large_stl.py` |
| 设备导入与资源提取 | `POST /api/assets`、`POST /api/assets/extract` |
| 地轨/桁架 | `parametricRail.js`、`parametricGantry.js`、`parametricHandlingGantry.js`、`server/urdf.py`、`server/handling_gantry.py` |
| 设备拓扑和 TCP | `src/robotSystems.js`、`src/tcpGeometry.js`、`src/TcpEditorDialog.jsx` |
| 工艺卡片元数据 | `server/workflows.py`、`server/skills/*.py`、`GET /api/workflow-skills` |
| 工艺策略注册表 | `src/processStrategyRegistry.js`、`src/processPackages/index.js`（切割使用 `cutting_library`） |
| 流程实例化/分支/调度 | `src/workflowMapping.js`、`src/workflowPlanning.js`、`src/processSimulation.js` |
| 逆解/避障/回放 | `src/scene.js`、`src/transitPlanning.js`、`src/poseIK.js`、`src/processViewport.js` |
| 流程库与下发 | `server/workflow_library.py`、`src/workflowLibrary.js`、`src/ProcessConfig.jsx` |
| 仿真和节拍报告 | `src/processReport.js`、`src/cycleAnalysis.js` |

## 新组件

若只是已有能力的配置封装，在 `server/skills/<name>.py` 中声明 `SKILL` 字典：独立 `type`、`label`、`description`、已有 `runtimeType` 和 `parameters`。参数项使用当前组件表单支持的数值、文本、checkbox、select、XYZ 向量；启动后通过 API 检查组件可见。

新的工艺类型（如打磨、焊接、钻孔、涂胶）使用**可插拔工艺包**接入，不要修改母板源码或核心规划器分支：

1. 运行 `python tools/new_process_package.py --type <type> --label <label>`，在项目 `resources/packages/process-package/<id>/` 生成 `robim-package.json`、`path.mjs` 和 `path.test.mjs`；
2. 在 `path.mjs` 中导出 `register({ registerProcessStrategy, THREE })`，声明默认速度、区域、`enforceFullPose`、参数表单与纯路径生成函数（坐标单位为米）；
3. 平台启动时 `src/pluginLoader.js` 通过 `/api/packages` 动态加载已安装包（`server/packages.py` 负责契约版本、能力集与 SHA256 校验），无需重新构建母板；
4. 按 [工艺策略包契约与开发闭环](process-package.md) 和 [资源与工艺包契约](package-contract.md) 完成三层验证与版本管理。

只有改变工件搬运拓扑、调度状态机或报告结构时，才需要修改 `processSimulation.js` / `workflowMapping.js` 的核心逻辑。

## 流程索引和版本

先请求 `GET /api/workflow-library/index`。索引包含文件夹 `folderPath` / `indexPath`、组件类型和版本摘要。完整历史内容通过 `GET /api/workflows/{id}/versions/{version}` 获取。

创建分类用 `POST /api/workflow-folders`：`{name, parentId}`。创建流程用 `POST /api/workflows`：`{name, description, folderId, nodes, edges, loopWorkpieces}`；追加版本用 PUT 并发送 `expectedVersion` / `basedOnVersion`。分类移动不改变历史版本。

在浏览器应用中调用现有 `dispatchWorkflow(scene, assets, savedWorkflow, {taskId, workpieceIds})`，再保存场景。场景保存 API 为 `PUT /api/scenes/{sceneId}`，已保存场景使用 `expectedUpdatedAt` 防止覆盖过期版本。不能直接用 HTTP 接口完成依赖浏览器的轨迹规划。

## 运行和检查

`启动平台.cmd`、`start-services.bat` 和 `node tools/launch_platform.mjs` 使用同一生产启动入口。启动时检查 Python 依赖，必要时使用 `tools/python-requirements.lock` 准备项目 `.venv`（Python 3.13+）。缺少前端构建时自动补齐，API 就绪后打开 `http://localhost:4174`。可用 `PORT` 修改端口，使用 `--no-open` 以纯命令行启动。启动器预设 `SCENE_SKIP_SEED=1`，并将 `SCENE_LIBRARY_PATH` 默认为本项目 `resources`。

开发用 `npm run dev`，先设置上述资源目录和跳过种子导入环境变量；`PORT` / `VITE_PORT` 分别控制后端与 Vite。测试用 `npm test` 与 `.venv` Python 的 `-m unittest discover -s server -p test_*.py`。完整 Node 测试中有两项依赖 `rgv-2-axis` 和 `parametric-gantry-rail` 设备；在验收副本按需导入后再运行。流程库端到端测试为 `node scripts/check-workflow-library.mjs`，使用临时资源库。

已有碰撞检查与节拍报告有近似和采样限制；以当前 README 和实际检查结果为准。不要将仿真通过写成真实工艺质量或真实控制器执行已经验证。
