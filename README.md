# RoBIM 工艺平台 Skill（robim-process-platform）

<p align="center">
  <img src="assets/cover.png" alt="No thanks, I use AI" width="400" />
</p>

## 功能背景

很多项目在售前阶段就需要向客户展示工艺能力，但这时需求通常还没完全确定，也不一定有足够的产研、工艺和设计资源投入。客户又希望尽快看到一个可视化 Demo，光靠文字和 PPT 很难把方案讲清楚。

现在的 AI 模型确实可以从零生成场景、代码和界面，但要把需求梳理完整，再反复调整到一个看起来合理、逻辑顺畅、能拿出去演示的效果，仍然要花不少时间和精力，结果也不一定稳定。

这个 Skill 的目的，就是基于现成的 RoBIM 平台母板，把重复的场景搭建、资料查找、工艺配置和演示准备工作先做掉，让售前阶段更快拿出一个能沟通的方案。
## 终版工作流（强制）

这个 Skill 不是“只写方案 HTML”的调研助手，也不是“只下载 EXE”的一次性脚本。它的硬性闭环是：

```text
竞品/工程资料调研
    → 方案比选与用户确认
    → 调研资料、方案和平台对象写入项目索引
    → 首次自动下载并部署平台源码（后续复用同一份源码）
    → 在源码平台创建/导入场景、工艺包、流程、测试零件和仿真任务
    → 浏览器内规划、干涉检查和真实回放调试
    → 锁定版本与验证记录
    → 生成可导入的 station.zip，按需构建独立 Release
```

### 三条不可绕过的门禁

- **没有外部竞品来源，不进入正式方案生成**：每个关键设计判断都要有来源 URL、标题、核查日期、借鉴点和差异说明。
- **没有用户确认，不进入正式建模**：先给出 2~4 个方案选项和推荐理由；确认结果写入项目 `delivery/`，不能只留在聊天记录。
- **没有平台真实仿真，不允许交付**：必须在锁定的平台源码中看到代表性任务的规划和回放；后端接口成功、JSON 校验通过、HTML 生成成功都不等于仿真通过。

### 平台仓库索引与自动部署

Skill 与平台源码分仓。项目使用 `delivery/platform-lock.json` 锁定平台仓库地址、源码绝对路径、提交号、运行时和 Skill 版本。首次使用时，Skill 检查 `ROBIM_PLATFORM_ROOT`、锁定文件和用户指定路径；确认不存在源码后才从平台 GitHub 仓库克隆、安装依赖、构建和启动。后续调用只复用该源码并检查提交号，不重复下载、不用 Release EXE 替代调试。

调研完成后，Skill 要把外部来源、方案确认、平台提交号、场景 ID、流程版本、工艺包 ID、测试任务 ID 和验证报告路径写入项目索引，并同步到平台仓库的项目资料目录。这样其他 Agent 或后续会话可以从仓库索引重新定位调研结论和可视化成果，而不是依赖聊天上下文。

### 交付物判定

只有以下内容齐全才算完成：`delivery/platform-lock.json`、竞品与工程来源、用户确认记录、平台项目索引、已发布工艺包、场景/测试零件/仿真任务、浏览器规划与回放验证、`delivery/verification.json` 和 `*.station.zip`。平台源码、Skill 和工艺包保持分离；EXE/Release 只能作为最终体验交付，不能成为后续 Skill 调试的唯一环境。

## 功能对象

主要用于：

- 售前阶段的工艺 Demo 演示；
- 自动化工作站、产线和工艺方案参考；
- 客户需求沟通、方案比选和产品预研；
- 后续正式工程实施前的思路验证。

## 能力边界

初版输出定位为**概念级到中保真的工艺场景和方案**，重点是把设备布局、工艺逻辑、动作流程和软件交互可视化出来，不等同于最终工程设计或生产程序。

平台支持导入场景模型、配置设备和流程，也可以继续优化工艺 Demo。但如果要进一步完善机械细节、补齐精确 CAD、校准真实机器人参数、完成生产级路径和现场工艺验证，就需要继续投入工程时间，这不属于 Skill 的默认范围。

因此，初版 Demo 中的简化模型、估算节拍和初步路径，都应明确标注为方案参考或待验证内容，不能直接当作生产交付结论。

## 有什么优势

- **有现成的平台界面**：不是每次从零做一个动画，而是在带有自有品牌风格的 RoBIM 仿真平台里展示方案。
- **可以现场调整**：支持工艺流程调整、参数修改、测试件导入、路径重新生成、干涉检查和节拍分析。
- **资源可以复用**：常用机器人、外部轴、夹具、工作台、工具和场景可以持续沉淀，后续项目直接组合使用。
- **源码可继续定制**：平台母板和工艺包结构清晰，可以借助 AI 编程工具按需求调整界面、流程和功能。
- **方案和 Demo 一起交付**：除了可交互场景，还能输出竞品调研、设备资料、工艺参数、节拍分析和场景参考索引。

## 和传统仿真软件 MCP / Skill 的区别

Visual Components、RoboDK、RobotStudio、ROBOGUIDE 等成熟仿真软件，通常更适合工程执行阶段的机器人选型、可达性验证、离线编程和详细仿真。它们的专业能力很强，也可以用于售前，但展示时通常还是基于第三方软件环境或工程工具界面。

这个 Skill 的重点不在于替代这些软件，而在于**用自有品牌的软件界面快速讲清楚工艺方案**：客户看到的不只是机器人能不能走通，还能看到我们自己的软件如何配置工艺、调整流程、检查干涉和分析节拍。

两者可以互补：售前阶段先用 RoBIM 快速做方案展示和需求沟通，进入正式工程阶段后，再结合专业仿真软件完成更细的验证和实施。

## Skill 会做什么

Skill 会按下面的顺序工作：

1. **查看可复用资源**：先检查当前是否已有可复用的场景、设备、工艺包、流程和测试件。
2. **调研竞品公司**：优先逐家公司查工作站、产线和实际案例；先查已有名单，再继续补充其他相关集成商。有相关案例就列出来，并记录来源。
3. **调研设备和部件**：查询机器人、地轨、桁架、变位机、夹具、工具头和防护结构的厂家资料、外形尺寸和机构形式。
4. **搭建中保真场景**：优先复用可信模型，缺少模型时按资料制作简化模型，并明确哪些是待确认项。
5. **配置工艺包和流程**：定义工艺路径、工具姿态、关键参数、设备动作和上下料流程。
6. **生成测试件路径**：结合场景导入客户工件或生成测试件，应用工艺流程，生成初步路径并进行回放。
7. **完成基础分析**：根据当前模型和参数，进行可达性、干涉、流程调整和节拍估算。
8. **输出方案资料**：整理调研内容、参考对照、工艺步骤、难点、参数库、节拍分析和场景设计参考索引。

## 输出内容

最终输出通常包括：

- 可交互的 RoBIM 工艺 Demo；
- 竞品公司及工作站/产线调研；
- 设备与部件资料参考；
- 工艺场景和流程说明；
- 测试件及初步工艺路径；
- 工艺参数范围和参数库用法；
- 节拍分析及估算边界；
- 场景设计参考索引；
- 可继续编辑和扩展的平台源码及资源包。


- **适配 Agent**：Kimi Code、腾讯 WorkBuddy、Trae（豆包 MarsCode）、OpenAI Codex、Claude Code 等支持 `SKILL.md` 的宿主。
- **核心原则**：母板与工艺包、设备资源、场景资源、项目交付包彻底解耦；母板迭代不影响已生成或已交付的包，用户之间可通过目录或 `.zip` 交换工艺包与资源。

---

## 1. 整体架构与能力范围

### 1.1 分层结构

| 层级 | 内容 | 是否随母板升级被修改 |
| --- | --- | --- |
| **平台母板（Platform Master）** | React/Vite/Three.js 前端、FastAPI 后端、运动规划器（RRTConnect + 全姿态逆解）、碰撞/干涉检查、区域互锁调度、流程库版本管理、回放与节拍报告 | 否（通过 `contractVersion` 向后兼容） |
| **可插拔包（Packages）** | 工艺包（`process-package`）、设备资源包（`device-asset`）、场景资源包（`scene-package`） | 否（安装在 `resources/packages/`，独立版本管理） |
| **项目交付包（Project Bundle）** | 客户场景、锁定的依赖包及哈希、流程快照、需求与验证记录、方案文档 | 否（按交付时版本原样复现） |

### 1.2 母板提供的能力（当前契约版本 `v1`）

- **场景与设备**：URDF 机器人/外部轴加载、参数化地轨/龙门/上下料桁架、静态网格工作台/夹具/标记区、父子挂载与吸附点。
- **运动规划**：`solvePositionIK` / `solvePoseIK` 全姿态逆解（位置 + 工作轴方向 + 可选自转锁定）、多轮姿态逼近、RRTConnect 关节空间避障、单轴运动约束。
- **工艺与调度**：工件流转、工序依赖图、搬运区/工艺区/共享区资源锁、并行任务调度、不可变流程版本与指定工件下发。
- **仿真与报告**：轨迹回放、OBB + 网格干涉检查、膨胀区与安全距离提示、节拍分析、验证报告导出。
- **平台能力集标识**（`server/packages.py`）：
  `process-strategy-registry`、`full-pose-ik`、`workflow-library-v1`、`urdf-joints-v1`、`single-axis-motion`、`dynamic-esm-plugins`。

### 1.3 能力边界（明确不覆盖的范围）

- 仿真规划在**浏览器 Three.js 环境**中执行；后端接口成功或 JSON 结构校验通过**不代表**运动学、碰撞或工艺已验证。
- 不自动生成真实机器人控制器离线程序、不连接或驱动真实设备；真实设备执行与工艺质量（材料去除、表面粗糙度等）需另行实测。
- STEP 转网格不能自动证明轴拓扑、零位、限位或 TCP 正确；无客户 CAD 时生成的参数化工具/工件属于待确认假设。
- 交付物为**带安装入口的源码平台**（需 Python 3.13+、支持 Vite 6 的 Node.js），不是零安装 EXE。

---

## 2. 插拔规则（包契约与复现机制）

### 2.1 统一清单 `robim-package.json`

每个可交换包根目录必须包含 `robim-package.json`（`schemaVersion: 1`）：

| 字段 | 约束 |
| --- | --- |
| `kind` | `platform-master` / `process-package` / `device-asset` / `scene-package` / `project-bundle` |
| `id` | 全局唯一，匹配 `^[a-z0-9][a-z0-9._-]{1,79}$`（推荐 `团队.名称`，如 `robim.grinding`） |
| `version` | 语义化版本 `MAJOR.MINOR.PATCH`；算法、参数或网格变更必须递增版本 |
| `contractVersion` | 依赖的平台契约主版本，当前母板为 `1` |
| `requiredCapabilities` | 所需平台能力数组，如 `["process-strategy-registry", "full-pose-ik", "dynamic-esm-plugins"]` |
| `entry` / `runtimeType` | 工艺包入口（默认 `path.mjs`，纯 ESM）与工序类型标识（`^[a-z][a-z0-9_-]{0,31}$`） |
| `defaults` / `poseConstraints` / `parameters` | 默认速度/区域、位姿约束与流程卡片表单 schema |
| `dependencies` | `[{ id, kind, version }]`，声明依赖包的精确版本 |
| `files` | `[{ path, sha256 }]`，覆盖包内全部文件（不含清单自身），用于完整性校验 |

### 2.2 安装、加载、升级与卸载

1. **安装**：通过 `install_package.py` 或 `POST /api/packages/install` 安装目录或 `.zip`。自动校验路径越界、符号链接、文件数量/体积（API 上传上限 512 MB）及逐文件 SHA256。
2. **兼容门禁**：仅当 `contractVersion <= 母板契约版本` 且所需能力全部存在时标记为 `compatible`；否则标记为 `incompatible` / `missing-capability`，拒绝加载但不影响母板与其他包。
3. **运行时加载**：前端启动时 `pluginLoader.js` 拉取兼容工艺包，通过 `/api/packages/<kind>/<id>/module` 原生 `import()` 加载并注入 `THREE`。**新增工艺包无需修改 `src/`、无需重新编译母板，刷新页面即生效。**
4. **覆盖与冲突**：同 ID 重复安装需显式 `--overwrite`；工艺包不得占用内置类型名（`handling`、`cutting`、`camera`、`waiting`、`home`、`decision`）。
5. **卸载保护**：仍被场景流程引用的工艺包禁止删除。
6. **交付复现**：`package_project.py` 仅打包所选场景实际引用的设备、流程与工艺包，并在交付包根级 `robim-package.json`（`kind: project-bundle`）中锁定母版版本与全部依赖的版本/哈希。在新母板或他人机器上按锁定版本安装依赖即可复现。

---

## 3. AI 接到提示词后的执行与新增决策流程

当用户输入需求（例如：“搭一套桁架上下料 + 曲面工件打磨场景”）时，AI 按以下顺序决策：

```text
读取 platform-manifest.json 与 library-index.json
        │
        ▼
拆解业务范式：搬运上下料（可选） + 工艺过程
        │
        ├─ 1. 搬运段：匹配拓扑模板（固定工位 / 桁架上下料 / 外部轴协同），无搬运则省略
        │
        ├─ 2. 设备与工具：检索资源库 → 有已验证 URDF/参数化设备则复用；无则新建或标记假设
        │
        └─ 3. 工艺段：检索流程库与已安装工艺包
                │
                ├─ 已有同类型工艺 → 仅调整参数、重组流程并下发新版本
                ├─ 已有算法但需新参数卡片 → 声明式配置封装
                └─ 无对应工艺 → 新增可插拔工艺包（必须先确认工艺定义、TCP 朝向、选型与工具截取）
        │
        ▼
生成项目 → 实现/配置 → 三层验证（纯几何 → 逆解 → 浏览器回放） → 记录证据 → 方案与打包
```

- **缺项提问**：用户资料中已有的信息直接引用，避免重复提问；影响实现的关键缺项（工艺步骤、TCP 工作轴/参考系/容差、机器人品牌型号、法兰工具截取）集中一次问清。
- **授权假设**：若用户要求“先按假设验证”，AI 可将假设逐项写入 `delivery/requirements.json` 的 `assumptions`，并将 `confirmation.status` 保持为 `pending`。

---

## 4. 新增内容的规范（AI 会新增什么、怎么新增）

### 4.1 新增工艺策略包

- **命令**：在项目内运行 `python tools/new_process_package.py --type <type> --label <名称> [--zip <分享包.zip>]`，生成并安装到 `resources/packages/process-package/robim.<type>/`。
- **目录结构**：`robim-package.json` + `path.mjs` + `path.test.mjs`。
- **代码约束**：
  - `path.mjs` 导出 `register({ registerProcessStrategy, THREE })`，**零外部 import**（几何计算使用注入的 `THREE`），禁止访问 DOM、网络或文件系统。
  - `generate(operation, workpiece)` 必须是**无副作用纯函数**，输出 `{ kind, position: [x,y,z], tcpQuaternion?, freeRoll? }[]`。
  - **单位红线**：输出坐标一律为**米**；界面参数（`stepMm`、`safeHeightMm`、`standoffMm`）为**毫米**，使用前除以 `1000`；工件 `position`/`size`/`thickness`/`contour.points` 均为米。
  - 自定义参数必须声明在清单 `parameters` 中，才能在流程保存/下发后保留。
  - 修改包内容后必须递增 `version` 并同步更新 `files` 的 SHA256。
- **验证闭环**：依次通过纯几何测试（`node --test path.test.mjs`）→ 逆解可达性与姿态容差测试 → 浏览器真实规划与回放，缺一不可。

### 4.2 新增设备与末端工具

- **可动结构**：机器人、机械臂、地轨、龙门、上下料桁架、变位机、外部轴必须建为带 `link/joint/axis` 的 URDF 或参数化轴关系资源；工作台、夹具、料框、围栏、工件才可作为静态网格。
- **机器人选型**：优先复用资源库同型号已验证 URDF；用户未指定品牌型号时，按负载、臂展、轴数、安装方式和工艺需求匹配，记录选型理由并标为 `assumed`（待确认）。
- **末端工具与 TCP**：从机器人法兰安装面截取或参数化建模独立工具，挂接到法兰 link（静态网格资产的 link 名为 `body`），设置 TCP 后截图留存并请求用户确认。

### 4.3 默认测试工件与数据导出

- **默认 4 块测试件**：通过拓扑模板生成项目时，AI 按工艺需求在默认任务中创建 **4 块测试工件**（`--test-parts` 可调整，`--workpiece-shape cylinder|saddle|flat` 指定曲面类型），并保证 `tasks[].workpieceIds` 与工件列表同步。
- **网格与层级树实体**：每块测试件同时生成匹配曲面高度场的 STL 网格资产（`test-part-<shape>-...`）、工艺工件条目（`process.workpieces`）和场景层级树实体（`scene.instances` 中的 `isTestWorkpiece` 实例）。移动层级树中的工件实体时，工艺工件位姿同步更新并清除过期轨迹。
- **右键导出工件**：顶部工具栏不放置导出入口；在工艺任务树中**右键点击工件**，或在场景层级树/视口中右键工件实体，唤出上下文菜单选择 **“导出工件”**（单件）或 **“导出全部工件数据”**。
- **导出格式（`robim-test-parts.json`，`schemaVersion: 1`）**：包含坐标系约定（长度米、工艺参数毫米、ZYX 欧拉角、TCP +Z 工作轴）、网格文件相对路径与 SHA256、工件几何参数（曲面类型、尺寸、曲率半径、轮廓）、位姿、工序参数、位姿约束及轨迹摘要。ZIP 包同时附带引用的二进制 STL 网格，便于下游解析分析。离线导出命令：`python tools/export_test_parts.py --project <目录> [--output <json或zip>]`。

### 4.4 新增流程、验证记录与交付

- **流程编排**：使用“产品线 / 构型 / 工艺”层级分类；合理配置区域互锁（如 `搬运区`、`打磨区`）与双机节拍（等待点或回 HOME）；流程保存为不可变新版本，不覆盖历史。
- **验证与方案**：`delivery/verification.json` 中每条结论如实标记 `pass` / `fail` / `not_run` / `estimate` 并附项目内证据文件路径；`pass` 必须有实际证据。打包后解包复验启动入口。

---

## 5. 不会新增 / 禁止新增的内容规范（红线）

1. **不污染母板核心代码**：不为新工艺在 `scene.js`、`processSimulation.js`、`workflowMapping.js` 中添加硬编码 `if (type === 'xxx')` 分支；不通过重新编译母板来安装工艺包；不修改 `processStrategies` 内置类型定义。
2. **不伪造建模与选型**：禁止把可动结构作为静态 STL 整体导入或按任意平面“切一半”；禁止虚构机器人品牌型号、零位、限位或将推测的 TCP 写成“已确认”。
3. **不伪造验证结论**：未在浏览器实际运行规划/回放的检查不得标为 `pass`；后端成功或 JSON 校验通过不得写成“运动仿真已验证”；不夸大仿真结论为真实工艺质量合格。
4. **不绕过确认与打包门禁**：`confirmation.status` 为 `pending` 或缺少验证证据时，不将其标记为完成交付，不强行绕过 `validate_project.py` / `package_project.py` 检查。
5. **不编写有副作用的工艺包**：不在 `path.mjs` 中引入裸模块（如 `import * as THREE from 'three'`）、不发起网络请求、不操作 DOM、不修改输入工件对象。
6. **不擅自覆盖与外传**：不覆盖已有项目目录、已安装包或母版资产（除非用户明确授权 `--force` / `--overwrite`）；不更新母版快照（除非用户明确要求）；不上传凭证、密码或客户敏感文件。
7. **不驱动真实设备**：不自动上传控制程序、不连接或驱动真实机器人。

---

## 6. 快速开始与命令速查

```bash
# 1. 安装 Skill 到指定 Agent（kimi / agents / workbuddy / trae / codex / claude）
python scripts/install_skill.py --agent kimi

# 2. 从母板生成客户项目（可选标准拓扑模板）
python scripts/init_project.py --destination <目录> --name <项目名> --template gantry-handling-process --asset-id <设备ID>

# 3. 启动项目，首次自动准备依赖及构建（Python 3.13+）
cd <项目目录> && node tools/launch_platform.mjs

# 4. 新增免编译可插拔工艺包（刷新浏览器即用）
python tools/new_process_package.py --type grinding --label 曲面打磨 --zip delivery/robim-grinding-1.0.0.zip

# 5. 安装/查看团队分享的工艺包或资源包
python tools/install_package.py --project <目录> --source <包目录或zip>
python tools/install_package.py --project <目录> --list

# 6. 结构校验、方案生成与交付打包
python scripts/validate_project.py --project <目录>
python scripts/make_proposal.py --project <目录> [--pdf]
python scripts/package_project.py --project <目录> --output <交付.zip>

# 7. 通用设备回流母版（需先验收）
python scripts/contribute_asset.py --project <目录> --asset-id <设备ID> [--verified]
```

更多细节参见 `references/` 目录：
- `package-contract.md`：统一包契约与兼容规则
- `process-package.md`：工艺包接口与三层验证闭环
- `process-definition.md`：新工艺定义、TCP 朝向与逆解参数映射
- `topology-templates.md`：标准场景拓扑模板
- `asset-ingestion.md`：模型资产与工具 TCP 导入红线
- `agent-setup.md`：多 Agent 安装与调用指南
