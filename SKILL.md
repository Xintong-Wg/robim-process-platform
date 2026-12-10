---
name: robim-process-platform
description: 根据客户需求、STEP/CAD 模型和工艺资料，基于 RoBIM 平台母版交付“搬运上下料（可选）+ 工艺过程”的可运行仿真平台与验证方案；支持复用已有工艺或开发新工艺策略包。
whenToUse: 当用户需要基于 RoBIM 平台搭建机器人搬运/上下料与加工工艺场景、扩展新工艺策略包、验证逆解可达性与位姿约束、生成客户仿真方案时使用。
metadata:
  version: "2.0.0"
  platforms: "kimi-code, workbuddy, trae, doubao-marscode, codex, claude-code"
---

# RoBIM 工艺平台与方案生成

交付客户专属、可继续编辑的 RoBIM 平台，以及对应同一实现的验证方案。业务统一为**搬运上下料（可选） + 工艺过程（路径策略 + 位姿约束逆解）**；场景、UI、运动规划与碰撞回放复用平台母版，新工艺只扩展策略包，设备与工具按需求建模或复用。

本 Skill 适配 Kimi Code、WorkBuddy、Trae（豆包 MarsCode）、Codex、Claude Code。所有相对路径（`scripts/`、`references/`、`assets/`）均以本 `SKILL.md` 所在目录为基准；多 Agent 安装与调用方式见 [多 Agent 安装指南](references/agent-setup.md)。

## 开始前

1. 读取 `assets/platform-manifest.json` 和 `assets/library-index.json`，了解母版版本、现有设备、样例场景、拓扑模板（`templates`）及流程分类。不要读取整个大型场景 JSON。
2. 按业务范式拆解需求：
   - **搬运上下料（可选）**：优先从 [标准拓扑模板](references/topology-templates.md) 选择骨架（`fixed-station-process` / `gantry-handling-process` / `external-axis-process`）；无搬运需求时省略搬运段。
   - **工艺过程**：区分“复用已有工艺换参数 / 重组流程”和“新增工艺策略包”。检索流程库分类、组件类型与设备，优先复用已验证能力。
3. **新工艺必须先确认工艺定义、TCP 朝向，以及可动结构建模、机器人选型和末端工具截取。** 用户已给出的信息直接整理依据，避免重复提问；缺失时按 [新工艺定义与 TCP 映射](references/process-definition.md) 一次问清关键缺项，不猜测关键工艺语义、不发布未确认组件。
4. 将输入、确定值、假设和未解决项写入项目的 `delivery/requirements.json`（模板见 `assets/requirements.example.json`，不可当作已确认要求）。

## 生成客户项目

读取 [平台接口与扩展位置](references/platform.md)，用以下命令生成独立目录：

```text
python scripts/init_project.py --destination <新项目目录> --name <项目名> [--template <拓扑模板ID>] [--scene-id <样例ID>] [--asset-id <设备ID>]
```

- 未选样例时创建空客户场景，仅带无网格依赖的参数化设备；传 `--template` 会预置骨架流程、分类和示例工件。
- 可多次传 `--asset-id`；`--scene-id` 自动带入样例引用设备。后续用 `python scripts/import_resources.py --project <目录> --asset-id <设备ID>` 追加设备。
- 生成后执行 `python tools/setup_platform.py` 安装依赖并构建（Python 3.13+、支持 Vite 6 的 Node.js，首次需网络）。需要 STEP 转换时加 `--cad`；已有 CAD 环境可设 `CAD_PYTHON`。交付物是带安装入口的源码平台，不要称为零安装 EXE。

## 场景与资产建模红线

- 机器人、机械臂、地轨、龙门、上下料桁架、变位机和外部轴必须生成或复用带 link/joint/axis 的 URDF 或参数化轴关系资源；工作台、夹具、料框、环境才可作为静态网格。禁止把可动结构作为静态 STL 导入或任意切面拆分。详见 [模型资产与工具 TCP 导入红线](references/asset-ingestion.md)。
- 机器人必须明确品牌和型号；未指定时按负载、臂展、轴数、安装方式和工艺需求匹配，记录选型依据并标为待确认，禁止虚构已确认设备。
- 末端工具从场景模型的机器人法兰安装面截取为独立工具资源，设置 TCP 后截图与用户确认，再进入规划与方案。截图与确认依据写入 `requirements.json` 和 `verification.json`。
- 原始 CAD 保留在项目 `inputs/`。已有型号复用已验证 URDF；地轨、桁架复用参数化实现。无法从外形确定零位、限位或轴关系时标记候选并补问。
- 项目中新建或重建的通用设备，验收后可用 `python scripts/contribute_asset.py --project <目录> --asset-id <ID> [--verified]` 回流母版资源库（自动校验可动结构红线并更新哈希索引）。

## 工艺策略实现与验证

- 仅复用现有算法时，可在 `server/skills/<name>.py` 声明 `SKILL` 元数据插件；新运动/加工工艺必须使用**工艺策略注册表**，禁止只改卡片名称或硬编码 `runtimeType='cutting'`。
- 按 [工艺策略包契约与开发闭环](references/process-package.md) 执行：
  1. 在项目内运行 `python tools/new_process_package.py --type <type> --label <label>` 生成策略包与流程卡片骨架；
  2. 在 `src/processPackages/<type>/path.js` 实现纯路径生成（输出单位为米），在 `index.js` 声明默认速度、区域和位姿约束；
  3. 依次通过**纯几何测试 → 逆解可达性与姿态容差测试 → 浏览器真实规划与回放**三层验证。
- TCP 朝向按已确认的参考系、工作轴、姿态和容差配置；法兰限制与 TCP 限制分别配置，映射规则见 [新工艺定义](references/process-definition.md)。
- 流程分类使用“产品线 / 构型 / 工艺”层级，保存为新版本并保留历史；通过平台界面下发到指定场景、任务和工件。
- 当前规划器在浏览器 Three.js 环境执行。必须在浏览器中实际加载模型、检查轴运动、调用规划并回放；后端成功或 JSON 校验通过不代表运动仿真已验证。
- 根据修改运行相关测试与生产构建，用 `python scripts/validate_project.py --project <目录>` 检查结构（初始空项目可加 `--allow-empty`，但不能作为完成交付）。

## 方案与交付

将实际验证结果写入 `delivery/verification.json`（结构见 `assets/verification.example.json`）。每条结论区分已验证、失败、未验证、估算，并关联测试、截图或报告路径；未执行的检查不能填写通过。

```text
python scripts/make_proposal.py --project <目录> [--pdf]
python scripts/package_project.py --project <目录> --output <交付ZIP> [--scene-id <场景ID>]
```

- 方案读取需求、设备、流程版本和验证证据，输出 `delivery/方案.md`、`delivery/方案.html`；`--pdf` 使用本机 Chrome/Edge 输出。按场景打包时两条命令传相同的 `--scene-id`。
- 打包会校验方案与场景、需求、验证记录一致；修改后需重新生成方案。只有工艺定义、验收标准和 TCP 朝向有确认依据后才将 `confirmation.status` 改为 `confirmed`。
- 打包仅携带所选场景引用的设备、流程及历史版本，排除环境、缓存和日志。打包后解包检查，并通过 `启动平台.cmd` 或 `node tools/launch_platform.mjs` 复验启动入口。

不要自动上传程序或驱动真实机器人。仿真结论仅覆盖实际运行的验证项目；真实设备执行与工艺质量实测需另行处理。

## 更新母版

仅在用户明确要求更新母版时执行：

```text
python scripts/snapshot_platform.py --source <平台源码目录>
python -m unittest discover -s skills/robim-process-platform/tests -v
```

快照包含当前工作树（含未提交代码），记录提交号、文件哈希和资源索引；不会修改已生成的客户项目。每次执行大命令时控制输出在 200 行以内，长日志先落盘再按关键词读取。
