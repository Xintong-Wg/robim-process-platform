# RoBIM 资源与工艺包契约（v1）

本契约定义母板（Platform Master）、工艺包（Process Package）、设备资源（Device Asset）、场景资源（Scene Package）和项目交付包（Project Bundle）的分离与插拔规范。目标是：**母板迭代不破坏已生成或已交付的包；用户之间可以通过目录或 `.zip` 交换工艺包与资源包。**

## 1. 统一清单 `robim-package.json`

每个可交换单元根目录必须包含 `robim-package.json`：

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `schemaVersion` | `1` | 清单结构版本，当前固定为 `1` |
| `kind` | `string` | `platform-master` / `process-package` / `device-asset` / `scene-package` / `project-bundle` |
| `id` | `string` | 全局唯一标识，匹配 `^[a-z0-9][a-z0-9._-]{1,79}$`（建议 `团队.名称`） |
| `name` | `string` | 中文显示名 |
| `version` | `string` | 语义化版本 `MAJOR.MINOR.PATCH`；包内算法或参数变更必须升版本 |
| `contractVersion` | `int` | 依赖的平台契约主版本，当前母板为 `1` |
| `requiredCapabilities` | `string[]` | 所需平台能力，如 `process-strategy-registry`、`full-pose-ik`、`dynamic-esm-plugins` |
| `entry` | `string` | 工艺包入口（默认 `path.mjs`），必须为纯 ESM |
| `runtimeType` | `string` | 工艺包工序类型标识（匹配 `^[a-z][a-z0-9_-]{0,31}$`，不可占用内置类型） |
| `defaults` / `poseConstraints` / `parameters` | `object` / `array` | 工艺包默认速度/区域、位姿约束与表单参数 schema |
| `asset` | `object` | 设备资源包中的 `assets.json` 条目（含 `urdf`、`files`、`unit`、`joints` 等） |
| `dependencies` | `array` | `[{ id, kind, version, sha256?, path? }]`，声明依赖的工艺包或设备包精确版本 |
| `files` | `array` | `[{ path, sha256 }]`，列出包内全部文件（不含清单自身），用于防篡改与完整性校验 |
| `createdAt` / `author` / `description` | `string` | 元数据 |

## 2. 兼容与复现规则

1. **母板能力集**：平台启动时声明 `PLATFORM_CONTRACT_VERSION = 1` 与能力集（`process-strategy-registry`、`full-pose-ik`、`workflow-library-v1`、`urdf-joints-v1`、`single-axis-motion`、`dynamic-esm-plugins`、`process-package-workflows-v1`）。
2. **向后兼容**：`contractVersion <= 母板契约版本` 且所需能力全部存在时，包状态为 `compatible`；否则标记为 `incompatible` / `missing-capability`，平台拒绝加载该包但**不影响母板与其他包运行**。
3. **不可变安装**：包安装到 `resources/packages/<kind>/<id>/`。安装时逐文件校验 SHA256；同 ID 重复安装需显式 `overwrite`，母板升级不会修改已安装包。
4. **依赖锁定**：项目交付包（`project-bundle`）记录生成时母版版本及全部工艺包、设备包的 `id + version + sha256`。在新母板或他人机器上导入时，按锁定版本安装依赖即可复现，不依赖母板内置的默认版本。
5. **流程版本绑定**：流程库中的节点除 `runtimeType` 外，可记录 `packageId` 与 `packageVersion`；历史流程版本不可变，重新下发时使用当时绑定的工艺包版本。

## 3. 工艺包插拔接口（免编译）

工艺包目录结构：

```text
robim.grinding/
├── robim-package.json   # kind: process-package, runtimeType: grinding, entry: path.mjs
├── path.mjs             # 纯 ESM，禁止 import 裸模块或访问 DOM/网络
└── path.test.mjs        # 可选：纯几何与逆解测试
```

`path.mjs` 导出唯一入口：

```js
export function register({ registerProcessStrategy, THREE }) {
  registerProcessStrategy({
    type: 'grinding',
    label: '曲面打磨',
    defaults: { zone: '打磨区', pointSpeedMmS: 60, tcpToleranceDeg: 5, flangeTiltLimitDeg: 30 },
    poseConstraints: { workingAxis: '+Z', referenceFrame: 'surface-normal', lockRoll: true },
    parameters: [/* 表单字段 */],
    generate: (operation, workpiece) => { /* 返回路径点数组，position 单位为米 */ },
  });
}
```

- 平台通过 `GET /api/packages/process-package/<id>/module` 提供入口文件，前端 `pluginLoader.js` 使用原生 `import()` 动态加载并注入 `THREE`。
- 因此新增工艺包**无需修改 `src/`、无需重新构建母板**，安装后刷新页面即可在工艺配置和仿真中使用。
- `generate` 必须是纯函数；输出 `{ kind, position: [x,y,z], tcpQuaternion?, freeRoll? }[]`。

## 4. 工艺流程发布与场景包引用

1. **工艺包发布组件与流程。** `process-package` 的 `runtimeType`、策略入口和 `parameters` 描述新增组件。复用平台组件时，声明对应能力和依赖。`workflowTemplates` 是包内流程 JSON 的路径数组，每个文件进入 `files` SHA256 清单，工艺包及场景包均要求 `process-package-workflows-v1`。流程使用现有 `id / version / name / nodes / edges` 格式。需要场景设备的节点用 `data.bindingRole` 指明角色，组件参数在 `data.parameters`。
2. **安装工艺包完成入库。** 安装器先用组件注册表校验模板，再将模板和发布版本加入「流程库 → 已安装工艺包」。同 ID 同版本重装保留用户编辑后的当前版本。同版本内容冲突会拒绝安装。
3. **场景绑定已发布版本。** 场景清单和 `scene.json` 的 `workflowRefs` 填写相同的 `packageId`、`packageVersion`、`workflowId`、`workflowVersion`。可用 `manifestSha256` 锁定清单。`dependencies` 同时声明工艺包 ID、kind 和版本。`scene.json.workflowBindings[workflowId][bindingRole]` 提供实际设备绑定。执行工序用 `workflowTemplateId`、`workflowVersion`、`workflowNodeId` 对应来源。
4. **场景包安装验证引用。** 使用 `/api/packages/install` 或 `tools/install_package.py`，先装工艺包，再装场景包。声明 `workflowRefs` 的场景包包含 `scene.json`、`assets.json` 和已声明的 `assets/<id>/...` 文件。安装器校验工艺包、流程历史、组件注册、节点映射和角色覆盖，再登记设备和场景。未声明该字段的旧包保留原登记行为。
5. **交付验收。** 空资源目录只装工艺包时，两库就已可用。安装场景后，修改一个实际规划参数，保存新版本并下发，核对持久化工序的新参数、设备绑定和依赖。另跑整站规划及回放。`validate_project.py` 检查流程来源和工序映射。

## 5. 设备与项目包

- **设备资源包（`device-asset`）** 提供平台资产条目与网格/URDF。可动结构保留 link/joint/axis 或参数化定义。
- **项目交付包（`project-bundle`）** 包含客户场景、锁定的设备及工艺依赖、所引用的流程版本、需求、验收和方案文档。

## 6. 整站 ZIP v1

一个 `*.station.zip` 对应一个可编辑工作站。网站分发与本地文件使用同一格式：下载后在「项目库 → 导入」直接打开 ZIP，不需要解压或按顺序选择多个文件。不包含平台、Skill、缓存、脚本启动器或用户目录。旧独立包仍用于发布与维护。JSON 使用 UTF-8。

```text
robim-package.json                       整站清单
scene.json                               场景、流程绑定、仿真任务及测试零件
assets.json                              设备与零件网格的资产记录数组
assets/<assetId>/<file>                  对应记录 files 列举的全部本地文件
processes/<packageId>/robim-package.json 原工艺清单（原始字节不变）
processes/<packageId>/<file>             已发布入口、workflowTemplates 及其余声明文件
```

- 不加外层目录。根沿用 `schemaVersion: 1`、`kind: scene-package`、`contractVersion: 1`，另设 `stationVersion: 1`，`requiredCapabilities` 包含 `station-zip-v1`。根 `files` 为所有其他文件的相对路径和 SHA256，包含内层清单。路径使用 `/`，不得重复、越界、加密或使用符号链接。上限 1 GiB ZIP、2 GiB 展开、5000 项、4 MiB 根清单。
- `dependencies` 每项使用 `kind: process-package`、`id`、精确 `version`、`manifestSha256`。按依赖先后排列，包集合必须与 `workflowRefs[].packageId` 一致。清单和场景的 `workflowRefs` 相同，必须满足第 4 节；内层工艺包是唯一流程发布源，不能用场景快照替代。
- `scene.json` 的 `id`、`name`、`instances[]`、`workflowBindings` 与 `process` 为唯一数据源。`process.tasks[].workpieceIds` 引用 `process.workpieces[].id`。测试零件可内嵌轮廓、厚度、位姿与工艺属性；使用 `meshAssetId` 时随包带齐模型。`operations[]` 按 `taskId`、`workpieceId`、流程版本和节点绑定。`trajectories` 以工序 ID 为键，允许未规划。禁止单独维护重复的任务或零件副本。
- 生成：`python scripts/package_station.py --scene scene.zip --process grinding.zip --output demo.station.zip`。输入为已发布包 ZIP 或目录。保留零件和轨迹，不修改原件。生成后必须用目标平台做空库验收。
- 预检 `POST /api/import/preview` 提交 `file`，返回统计和整包 SHA256；校验和不代表发布者身份。用户确认可信后 `POST /api/import/execute` 再提交同一文件、`trustedSha256` 和 `conflict`。禁止自动确认陌生来源。工艺 ESM 在导入后由平台加载，预检不运行它。
- 安装位置相对于用户资源库：`packages/process-package/<id>` → `workflows`（含 `versions`）→ `assets.json` 与 `assets/` → `scenes/<id>.json`。任务与零件随场景显示，测试件可用已有导出功能。相同依赖复用，不覆盖冲突的工艺、流程版本或模型。相同场景 ID 默认 `rename` 导入副本，`skip` 跳过整站，`overwrite` 先备份旧场景。导入后打开场景，不自动运行。
