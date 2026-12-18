# 工艺策略包契约与开发闭环

本平台的工艺过程统一抽象为：**路径策略（生成路径点） + 位姿约束（运动规划逆解与容差验收）**。搬运上下料复用内置 `handling` 策略，新工艺以**独立可插拔包**交付，不修改母板源码、不重新编译前端。统一清单与版本兼容规则见 [资源与工艺包契约](package-contract.md)。

## 1. 包结构与安装位置

每个工艺包是 `resources/packages/process-package/<packageId>/` 下的独立目录（或同结构 `.zip`）：

```text
robim.grinding/
├── robim-package.json   # kind: process-package, runtimeType: grinding, entry: path.mjs, files+sha256
├── path.mjs             # 纯 ESM，零 import，导出 register({ registerProcessStrategy, THREE })
└── path.test.mjs        # 纯几何单元测试
```

- 安装：运行脚手架或 `python tools/install_package.py --project <目录> --source <目录或zip>`。
- 加载：平台启动时 `src/pluginLoader.js` 请求 `/api/packages`，动态 `import('/api/packages/process-package/<id>/module')` 并注入 `THREE`，调用 `register` 完成注册。
- 兼容门禁：包要求 `contractVersion <= 平台契约版本(1)` 且 `requiredCapabilities` 被母板满足；每次加载都会校验 SHA256。母板升级不会改动已安装包。

工艺场景交付时，工艺包还需携带受清单校验的 `workflows/*.json` 和 `workflowTemplates`。先验收组件库与流程库，再由场景绑定已发布模板的设备角色。详见 [工艺流程发布与场景包引用](package-contract.md#4-工艺流程发布与场景包引用)。

## 2. 生成工艺包

在项目根目录执行：

```text
python tools/new_process_package.py --type grinding --label 曲面打磨 --category 表面处理 --zone 打磨区 --speed 60 --zip delivery/robim-grinding-1.0.0.zip
```

- 生成后刷新浏览器即可在“工艺配置”中看到组件卡片，无需 `npm run build`。
- 新卡片阈值默认宽松并在卡片详情中公开，规则见 [阈值与极端采样](planning-thresholds.md)。若要设置 5°/30° 等严格值，需有对应工艺依据并显式配置；不得再把它们写成所有新工艺的默认值。先检查所用母版实际具备该交互与规划能力。
- 每次修改 `path.mjs` 或参数后，需递增 `robim-package.json` 的 `version` 并更新 `files` 中的 SHA256（或重新执行脚手架 `--force`）。

## 3. 实现纯路径策略（`path.mjs`）

```js
export function register({ registerProcessStrategy, THREE }) {
  registerProcessStrategy({
    type: 'grinding',
    label: '曲面打磨',
    defaults: { zone: '打磨区', pointSpeedMmS: 60, travelSpeedMmS: 150, tcpToleranceDeg: 180, flangeTiltLimitDeg: 360, tcpTiltLimitDeg: 360 },
    poseConstraints: { workingAxis: '+Z', referenceFrame: 'surface-normal', lockRoll: true },
    parameters: [{ key: 'stepMm', label: '路径步距', unit: 'mm', default: 25, min: 1 }],
    generate: (operation, workpiece) => [
      { kind: 'approach', position: [x, y, z] },
      { kind: 'grinding', position: [x, y, z], tcpQuaternion: [qx, qy, qz, qw], freeRoll: false },
      { kind: 'retract', position: [x, y, z] },
    ],
  });
}
```

- **零外部依赖**：禁止在 `path.mjs` 中 `import 'three'` 或访问 DOM/网络；几何计算统一使用注入的 `THREE`。
- **单位红线**：`position` 一律为**米**；界面参数（`stepMm`、`safeHeightMm`、`standoffMm`）为**毫米**，使用前除以 `1000`。工件 `position`、`size`、`thickness`、`contour.points` 均为米，旋转为 ZYX 欧拉弧度。
- **全姿态点**：工艺点输出 `tcpQuaternion`（工具局部 +Z 为工作轴、+Y 为参考切向）。`freeRoll: true` 时只约束 +Z 方向。
- **参数持久化**：自定义参数必须声明在清单的 `parameters` 中，流程保存/下发时才会保留。
- **过渡点**：`approach`、`retract`、`lift`、`transfer` 走过渡速度，由规划器处理空程避障。

## 4. 声明式位姿约束

| 字段 | 含义 |
| --- | --- |
| `defaults.tcpToleranceDeg` | 全姿态逆解的 TCP 角误差上限 |
| `defaults.flangeTiltLimitDeg` / `flangeReferenceAngleDeg` | 法兰相对目标夹角的允许偏差与目标角（工具沿法兰 +Z 朝上安装时目标角为 180°） |
| `defaults.tcpReferenceAngleDeg` / `tcpTiltLimitDeg` | TCP 相对世界 −Z 的目标夹角与允许偏差（工具朝上时为 180°） |
| `defaults.enforceFullPose` | 是否强制验收全姿态误差（默认 `true`） |
| `defaults.movesWorkpiece` | 是否按 6 点抓取-放置语义移动工件（仅搬运类为 `true`） |

## 5. 三层验证闭环

1. **纯几何层**：运行 `node --test resources/packages/process-package/<id>/path.test.mjs`，验证点数、步距、单位和进出刀高度。
2. **运动学层**：用代表性工件位姿验证 `solvePositionIK` 可达性、关节限位和 `angularError <= tcpToleranceDeg`，并检查工艺点远离臂展内圈与腕部奇异。
3. **浏览器回放层**：启动平台，加载真实场景，配置法兰工具 TCP（静态网格工具的 link 名为 `body`），执行“规划 → 干涉检查 → 回放 → 保存轨迹”，将截图与结果写入 `delivery/verification.json`。

通过三层验证后，在平台“工艺配置”中将组合流程保存为不可变版本，供后续项目下发复用；交付打包时 `package_project.py` 会自动把场景引用的工艺包与版本哈希写入交付包根级 `robim-package.json`。
