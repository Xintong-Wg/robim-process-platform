# 装配、落地与外部轴验收

在工艺路径生成之前完成；现有布局变化后重新运行。`parentLink` 有效和规划成功都不能证明装配正确。

## 工具与法兰

- 从实际 URDF/CAD 确定法兰安装面中心与外法线、工具安装面中心与外法线。法兰不一定沿 +Z；例如本库 ABB IRB4600 的法兰面沿 +X。此例不能推广成其它机器人的默认值。
- 工具保留完整连接结构，挂到存在的末端法兰 link。使用父级局部坐标求安装位姿，使两安装面中心重合、外法线相反；不可用移动 TCP 掩盖装错的工具几何。
- 静态 STL 在当前平台实际使用 `body` link；目录写成 `tool` 不会自动创建该 link。TCP 必须在真实工作面，说明工作轴与安装姿态。
- 近景查看接合面、工具完整性及 TCP；至少改变两个机器人关节再检查随动，不能只凭一张远景图验收。

## 公共地面与支撑

- 每个场景只有一个 `floorZ`（米）；落地设备的真实底面在该平面，不能用坐标原点或网格显示高度代替几何检查。
- 机器人抬高 200 mm 时应有对应高度实体固定底座，机器人挂到该底座上；底座底面落地、顶面承托机器人。禁止留空抬高。若装在地轨滑台上，则挂到实际运动 link，而非地轨固定 link。
- 工作台、上下料架、桁架立柱、地轨支座、变位机基础均检查落地。工具、工件、夹具、横梁无需直接接触地面，但必须有可追溯的支撑或运动父链。
- 标记区域、辅助坐标轴不作为落地设备；工件应由工作台或夹具支撑，不能为“所有设备落地”把工具和工件移到地上。

## 外部轴

- 依据实际机构建立一轴、二轴、三轴等资源；每个独立驱动轴对应一个 prismatic/revolute joint。声明名称、单位（米/弧度）、方向、零位、限位和初始轴值。未知值待确认，不能把“未定义”和合法零值混为一谈。
- 分清固定底座与运动轴。桁架若有两个 XYZ+R 搬运头，应建 8 个独立轴，而非统一当成 3 轴；这是当前 test1 的构型，不是全部桁架的默认值。

## 工艺数据契约（手工编辑场景 JSON 时必查）

`process.workpieces[]` 每个工件必须带齐字段，缺字段会让工艺仿真页渲染崩溃（白屏）：

- `position`（世界坐标，米）、`rotation`（弧度）——工艺视口按它摆放工件；
- `thickness`（米）、`contours`（闭合轮廓点数组）、`size`、`visible`——工件几何与显隐；
- 与 `instances[]` 中对应实例的位姿保持一致（实例有位姿父链时换算到世界坐标）。

验收时除 audit_scene_assembly 数值检查外，必须在浏览器实际打开工艺仿真页确认不白屏（test5 曾因此返工）。
- 每轴单独改变值，确认对应 link 及其工具/机器人运动，其它独立轴不随之变化；检查零位、两端限位和越限。参与机器人规划的外部轴还须接入所选 robotSystem 与规划开关，不能只有动画。

## 数值检查记录

在 `delivery/requirements.json` 的 `assetModeling.sceneAssembly` 数组中每个场景记录：

```json
{
  "sceneId": "实际场景ID",
  "floorZ": 0,
  "supports": [{"instanceId": "机器人ID", "supportId": "固定底座或外部轴ID"}],
  "toolMounts": [{
    "toolInstanceId": "工具ID", "robotInstanceId": "机器人ID", "flangeLink": "flange",
    "flangePoint": [0, 0, 0], "flangeNormal": [1, 0, 0],
    "toolPoint": [0, 0, 0], "toolNormal": [0, 0, 1]
  }],
  "externalAxes": [{"instanceId": "外部轴ID", "axisCount": 1, "jointNames": ["实际关节名"]}]
}
```

这些配合点、法线是相应 link/工具原点下的局部量，必须由模型确定，示例值不可照抄。无工具、无抬高支撑、无外部轴时，对应数组为空。

安装项目依赖后运行：

```text
node <skill>/scripts/audit_scene_assembly.mjs --project <项目目录> [--scene-id <场景ID>]
python <skill>/scripts/validate_project.py --project <项目目录>
```

新项目也自带 `tools/audit_scene_assembly.mjs` 和 `tools/validate_project.py`。检查读取实际 STL/URDF、参数化 URDF、实例变换和保存的轴值，输出 `delivery/assembly-validation.json`。默认底面/接合间隙容差 1 mm，安装面法线偏差 1°。同时检查父 link、TCP link、轴数、轴名、显式轴值与限位；失败会阻止含工具/机器人/参数化设备的项目通过交付结构校验。

数值检查仅覆盖保存姿态，不能证明 CAD 提取的接合点正确、安装强度、精确承托面积、动态随动、碰撞或工艺精度。必须补做浏览器近景、落地总览、逐轴运动及规划回放，并如实记录 `verification.json`。修改工具装配后清除旧轨迹、重新规划，旧截图/报告不再作为本次证据。
