# 工艺策略包契约与开发闭环

本平台的工艺过程统一抽象为：**路径策略（生成路径点） + 位姿约束（运动规划逆解与容差验收）**。搬运上下料复用内置 `handling` 策略，新工艺只需实现路径策略并声明位姿约束，不再修改核心规划器分支。

## 架构位置

| 层 | 位置 | 职责 |
| --- | --- | --- |
| 策略注册表 | `src/processStrategyRegistry.js` | 注册工艺类型、默认速度/区域、位姿约束、流程参数白名单 |
| 工艺包目录 | `src/processPackages/<type>/` | 新工艺的纯路径算法（`path.js`）、注册入口（`index.js`）、测试与 `process-package.json` |
| 自动加载入口 | `src/processPackages/index.js` | 导入各工艺包完成注册（脚手架自动维护） |
| 后端流程卡片 | `server/skills/<type>.py` | 声明 `SKILL` 字典，使 `/api/workflow-skills` 返回该工艺节点 |

规划器（`src/scene.js`）读取策略的 `defaults` 与 `enforceFullPose`：对工艺点执行全姿态逆解（`preferredDirection` / `preferredY` / `tcpQuaternion`），并校验关节限位、法兰倾角、TCP 倾角和 `tcpToleranceDeg`。流程映射（`src/workflowMapping.js`）只接受已注册的策略类型。

## 1. 生成工艺包骨架

在项目根目录执行（或加 `--project <项目目录>`）：

```text
python tools/new_process_package.py --type grinding --label 打磨 --category 表面处理 --zone 打磨区 --speed 50 --tcp-tolerance 5 --flange-tilt 25
```

脚本生成：
- `src/processPackages/grinding/path.js`：纯几何路径函数 `generateGrindingPath(operation, workpiece)`；
- `src/processPackages/grinding/index.js`：调用 `registerProcessStrategy`，声明参数表单与 `poseConstraints`；
- `src/processPackages/grinding/grinding.test.js`：第一层纯几何测试 + 第二层逆解与姿态容差测试；
- `src/processPackages/grinding/process-package.json`：工艺包元数据与验收状态；
- `server/skills/grinding.py`：流程库组件卡片元数据。

禁止把内置类型名（`handling`、`cutting`、`camera`、`waiting`、`home`、`decision`）用作新标识；标识需匹配 `^[a-z][a-z0-9_-]{0,31}$`。

## 2. 实现路径策略（纯函数）

`generate(operation, workpiece)` 必须是无副作用纯函数，输入工序参数和工件，输出路径点数组：

```js
{ kind: 'approach' | 'retract' | '<type>', position: [x, y, z], tcpQuaternion?: [x, y, z, w], freeRoll?: boolean }
```

- **单位红线**：`position` 一律使用**米**；`safeHeightMm`、`stepMm` 等界面参数为**毫米**，生成坐标前除以 `1000`。工件 `workpiece.position`、`size`、`thickness`、`contour.points` 均为米，旋转为 ZYX 欧拉弧度。
- **过渡点**：`approach`、`retract`、`lift`、`transfer` 等过渡点使用过渡速度，由规划器自动处理空程避障。
- **全姿态点**：工艺点尽量输出 `tcpQuaternion`（工具局部 +Z 为工作轴，+Y 为切向/参考方向）。若 `freeRoll: true`，逆解只约束工作轴方向，允许绕工作轴自转。
- **参数持久化**：需要在“流程库保存/下发”后保留的自定义参数，必须声明在 `parameters` 或 `parameterKeys` 中，否则序列化时会被丢弃。

## 3. 声明式位姿约束

在 `index.js` 中通过 `defaults` 与 `poseConstraints` 声明约束，无需修改 `scene.js`：

| 字段 | 含义 |
| --- | --- |
| `defaults.tcpToleranceDeg` | 全姿态逆解的 TCP 角误差上限（默认 10°） |
| `defaults.flangeTiltLimitDeg` | 法兰相对目标夹角的允许偏差（默认 30°） |
| `defaults.tcpReferenceAngleDeg` / `tcpTiltLimitDeg` | TCP 相对世界 −Z 的目标夹角与允许偏差 |
| `defaults.enforceFullPose` | 是否强制验收全姿态误差（默认 `true`） |
| `defaults.movesWorkpiece` | 是否按 6 点抓取-放置语义移动工件（仅搬运/翻转类为 `true`） |
| `defaults.allowSkipPoints` | 是否允许在工序面板跳过单点（默认 `false`） |

## 4. 三层验证闭环（必须按序执行）

1. **纯几何层**：运行 `node --test src/processPackages/<type>/<type>.test.js`，验证点数、步距、单位、进出刀高度。不通过不得进入浏览器调试。
2. **运动学层**：在同一测试中用代表性工件位姿验证 `solvePositionIK` 可达性、关节限位和 `angularError <= tcpToleranceDeg`。奇异点或不可达点必须在算法内处理，不能靠放宽容差掩盖。
3. **浏览器回放层**：启动平台（`node tools/launch_platform.mjs`），加载真实场景，配置法兰截取的工具 TCP，执行“规划 → 回放 → 干涉/节拍检查”，将截图与结果写入 `delivery/verification.json` 和 `process-package.json`。

通过三层验证后，在平台“工艺配置”中将组合流程保存为不可变版本（产品线 / 构型 / 工艺），供后续项目下发复用。
