# 工业工艺与机械设计依据

核查日期：2026-12-11。链接和结构化索引见 [来源目录](../assets/engineering-sources.json)。本文件给出本 Skill 的选源与引用方法；网页目录核查不等于阅读过收费标准全文。

## 先按问题找来源

| 要决定的内容 | 优先资料 | 禁止替代 |
| --- | --- | --- |
| 工作站安全、集成和风险边界 | 项目所在地要求、合同适用标准；GB/ISO 官方标准平台 | 把一段厂家宣传文字当成标准条款 |
| 机器人安装、负载、惯量、法兰、地基受力 | 精确品牌型号/机械变体/控制器版本的厂家产品及安装手册 | 从外形或“额定负载 kg”直接推断所有承载能力 |
| 工艺参数窗口 | 客户已评定工艺、匹配设备/耗材的厂家应用资料、试验记录 | 全材料共用一组速度/力/转速 |
| 图样公差与成品质量 | 客户图纸及其引用的 GPS、表面纹理、焊接/切割质量标准 | 用 IK 成功或播放流畅当成产品质量合格 |
| 导轨、丝杠、夹具、夹持和支撑 | 厂家料号目录、工程计算与项目载荷工况 | 用一个下载的外观模型证明结构设计成立 |

来源没有单一万能排序：制造商资料决定该产品允许工况，客户图纸决定目标质量，适用要求决定设计边界。发生冲突先写明冲突与采用理由，不能选择更宽松者掩盖不满足项。

## 标准入口与版本

- 中国项目先查全国标准信息公共服务平台与国家标准全文公开系统：`gb-11291-1`（GB 11291.1-2011）、`gb-11291-2`（GB 11291.2-2013）在此次查询页面均标为现行；`gb-20867-1` 是 GB/T 20867.1-2024 应用规范。**现行、修订项目、征求意见稿、未来实施版分开**，不得因 ISO 更新就擅自改写 GB 的编号/采标版本。
- `iso-10218-1`、`iso-10218-2`：2025 版分别覆盖工业机器人本体与应用/工作站集成安全。它们不能提供所有具体加工参数或覆盖所有加工危险。
- `iso-12100`：机械风险评估与风险降低；`iso-13849-1`：安全相关控制系统设计。按项目实际范围选用，不因建立一个示意场景就宣称完成合规认证。
- `iso-9409-1`：机械法兰板接口尺寸/标记；承载和安装仍查具体机器人/工具图纸。不得用“符合接口系列”替代孔系、定位和螺栓校核。
- `iso-9283`：性能与测试方法，不等于具体机器人已经达到绝对定位/轨迹精度。
- `iso-1101`：形位公差表达；`iso-21920-1`：轮廓法表面纹理标注。后者此次目录显示拟修订，仍需分别记录已发布版本与草案。

标准网站用于核实编号、状态、范围和修订单；需要引用具体限值/条款时取得可用原文并记录页码/条款。只读到摘要就填“仅摘要核查”，不可编造条款号。Skill 保存来源、必要的自述摘要与用户有权提供的项目资料，不整本转载收费标准。

## 按工艺选资料

### 打磨、抛光、去毛刺（优先建设）

从 `3m-abrasive-handbook` 资源工具包选择具体手册/清单，并读 `3m-success-factors`；它们适合识别磨料与工艺类别以及系统设计因素。这些资料用于选源和设计因素检查；具体手册仍需从资源入口取得，不能把示例跨材料、磨具直接泛化。用 `ati-application-sheet` 补齐材料去除需求，并在选型后取得该工具的产品/安装手册。

项目工艺卡至少记录：材料与硬度/状态、初始表面与目标质量、去除余量、磨料与粒度/型号、工具/磨盘直径、允许和目标转速、法向接触力及控制方式、柔顺方向与行程、进给、覆盖/搭接、走刀次数、TCP 工作轴/接触面、磨损补偿、夹持方式。接触力、材料去除率、温升及表面质量需要试验或已验证记录，几何法向与轨迹仿真不能单独证明。

不把机械臂 TCP 悬空走曲线称为“完成真实打磨验证”。区分几何路径、接触/力控模型、材料去除与成品检测的实际覆盖范围；缺失哪一层就标明。

### 切割

热切割几何质量入口 `iso-9013`，同时核对 `iso-9013-amd1`（2024 修订单）；条件范围以原文为准。设备参数查具体割源、割炬、耗材、材料和厚度对应的厂家 cut chart；`hypertherm-cut-charts` 仅示范资料结构，不是当下所有割源的配方。

卡片关联割速、割高、穿孔高度/延时、气体与电流、割缝/坡口及质量指标；不能把通用“安全高度”代替穿孔/切割工艺高度。

### 机器人弧焊

`iso-15609-1` 管 WPS 内容；`aws-d16` 提供机器人弧焊安装、安全、风险评估等专业系列入口，本次目录列 D16.1:2026、D16.2:2021、D16.3:2026。不能停留在“使用机器人就专业”的层面。

优先复用客户有效 WPS/WPQR 或匹配条件的厂商工艺资料；`fronius-wps` 为厂商 SWPS 包入口。明确材料、厚度、接头、焊位、焊丝/气体、热输入、参数范围、有效性和检测依据。WPS 格式标准、厂家推荐参数和工艺已评定是不同证据，不能互相冒充。

其它工艺按同样方法扩展，不为“信息全”无差别装入与任务无关的标准。

## 机械设计资料与模型配套

机器人先取厂家 CAD + 该型号安装图/手册。`abb-irb4600` 为当前案例官方入口，`abb-irb4600-spec` 可查基础载荷等资料；必须匹配 40/2.55 等变体和控制器，不能拿另一臂长/载荷的图替代。

- `thk-support`：尺寸图、导轨/丝杠等 CAD 和寿命计算。THK 官方公告称自 2026-06-01 并入 Online Services，访问时核对地区入口及会员权限。
- `misumi-cad`：按完整配置/料号下载，未定料号的样例预览不能当成最终件。
- `cadenas-partcommunity`：制造商认证目录入口，逐件确认供应商、料号和版本。
- `robodk-library`：仿真资产候选，具体使用路线与限制见 [模型来源与图纸重建](model-sourcing.md)。

底座和地轨不能只满足“看起来落地”：制造设计还要有机器人运行/急停载荷、工具及工件质量/重心/惯量、工艺反力、连接/锚固、刚度与变形等计算依据。当前场景装配审计只覆盖其声明的几何/轴关系项目，不代表完成结构强度或安装验收。

## 每一项生成决定如何留证据

在项目 `delivery/engineering-basis.json` 记录本次实际用到的来源和决定，结构可参考 [工程依据记录示例](../assets/engineering-basis.example.json)。这是新增的旁路记录约定，当前交付脚本不会因这个文件存在就自动认证工程有效性。

每项关键决定至少关联：对象/参数与单位、来源 ID、资料版本与页码/条款/图号、适用材料/型号/工况、提取值或计算、采用值、验证状态和证据文件。来源目录中的查阅日期不能代替项目当次复核。

数据不全时可继续做有标记的布局/参数化候选；不在缺少安装面、轴关系、工艺窗口或强度依据时发布“专业验收通过”的结论。项目 `requirements.json` 和 `verification.json` 链接这个记录，方案引用相同的决定 ID。

## 本次调研的边界

已查官方目录、文档入口和若干公开原文；未购买或阅读全部标准全文，未实测厂家工艺参数，未下载验收整个 RoboDK/厂家 CAD 库，未实现模型转换器。今后项目据此定向取材与验证，而非把本调研目录视作已验证设计数据库。

## 官方来源可点击目录

以下为本次核查的 33 项官方资料/资源入口。部分内容仅取得官方检索索引，或访问需动态签名/注册；具体边界见 JSON 的 `limitations` 和 `retrievalMethod`。

| ID | 资料入口 | 用途 |
| --- | --- | --- |
| `iso-10218-1` | [ISO 10218-1:2025 — Industrial robots](https://www.iso.org/standard/73933.html) | 机器人本体安全 |
| `iso-10218-2` | [ISO 10218-2:2025 — Industrial robot applications and robot cells](https://www.iso.org/standard/73934.html) | 机器人应用与工作站集成安全 |
| `iso-12100` | [ISO 12100:2010 — Risk assessment and risk reduction](https://www.iso.org/standard/51528.html) | 机械风险评估与风险降低 |
| `iso-13849-1` | [ISO 13849-1:2023 — Safety-related parts of control systems](https://www.iso.org/standard/73481.html) | 安全相关控制系统设计方法 |
| `iso-9409-1` | [ISO 9409-1:2004 — Mechanical interfaces, plates](https://www.iso.org/standard/36578.html) | 法兰接口尺寸、标记与互换性 |
| `iso-9283` | [ISO 9283:1998 — Performance criteria and test methods](https://www.iso.org/standard/22244.html) | 机器人性能与测试方法 |
| `iso-1101` | [ISO 1101:2017 — Geometrical tolerancing](https://www.iso.org/standard/66777.html) | 形位公差表达和解释 |
| `iso-21920-1` | [ISO 21920-1:2021 — Surface texture indication](https://committee.iso.org/standard/72196.html) | 表面纹理的图样标注 |
| `iso-9013` | [ISO 9013:2017 — Thermal cutting quality tolerances](https://www.iso.org/standard/60321.html) | 热切割几何质量与公差 |
| `iso-9013-amd1` | [ISO 9013:2017/Amd 1:2024](https://committee.iso.org/standard/87851.html?browse=ics) | 热切割标准修订单 |
| `iso-15609-1` | [ISO 15609-1:2019 — Arc welding procedure specification](https://committee.iso.org/standard/75556.html) | 弧焊 WPS 内容要求 |
| `gb-11291-1` | [GB 11291.1-2011](https://std.samr.gov.cn/gb/search/gbDetailedCNF?id=71F772D7DB68D3A7E05397BE0A0AB82A) | 中国项目工业机器人本体安全依据检索 |
| `gb-11291-2` | [GB 11291.2-2013](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=040D65C47800B4791185006816FA2AA5) | 中国项目机器人系统与集成安全依据检索 |
| `gb-20867-1` | [GB/T 20867.1-2024](https://std.samr.gov.cn/gb/search/gbDetailed?id=BD4qYcUlul8%3D&mode=p) | 机器人安全要求应用规范 |
| `aws-d16` | [D16 Committee published documents](https://www.aws.org/about/get-involved/committees/d16-committee-on-robotic-and-automatic-welding/) | 机器人弧焊安装、安全、风险评估与人员资格 |
| `3m-abrasive-handbook` | [3M Robotics Resource Toolkit — handbooks, checklists and design factors](https://www.3m.com/3M/en_US/metalworking-us/applications/robotic-abrasives/toolkit/) | 打磨、抛光、去毛刺的磨料选择与应用分类 |
| `3m-success-factors` | [Success Factors for Automated Abrasive Processes](https://www.3m.com.au/3M/en_AU/metal-working-au/applications/robotic-abrasives/success-factors/) | 负载、功率、磨料速度、夹持、磨损等设计因素 |
| `ati-application-sheet` | [Material Removal Application Sheet](https://ati-ia.com/products/deburr/deburring_home.aspx) | 材料去除应用需求采集入口 |
| `fronius-wps` | [Standard WPS packages](https://www.fronius.com/en/welding/products/accessories/wps-packages) | 机器人弧焊 SWPS 资料入口 |
| `hypertherm-cut-charts` | [How to use the cut charts — Powermax125 retrofit torch manual](https://xnet.hypertherm.com/docs/en/Powermax125_retrofit_torch_OM/bzv0315406918125.html) | 材料厚度、割高、速度、穿孔等参数来源示例 |
| `abb-irb4600` | [IRB 4600 product and downloads](https://www.abb.com/global/en/areas/robotics/products/robots/articulated-robots/medium-robots/irb-4600) | 官方 CAD、型号资料和产品手册入口 |
| `abb-irb4600-spec` | [IRB 4600 Product specification — 3HAC032885 (IRC5)](https://library.e.abb.com/public/2de81585a37949b4b1a6b43aaeb79ee3/3HAC032885%20PS%20IRB%204600%20on%20IRC5-en.pdf) | 基础受力、安装、负载与机械接口依据 |
| `thk-support` | [THK Online Services — 2026 transition and technical resources](https://www.thk.com/us/en/news/company/article-01062026-1.html) | 导轨、丝杠等尺寸图、CAD、寿命计算入口 |
| `misumi-cad` | [Download CAD data](https://us.misumi-ec.com/guide/category/ecatalog/use_cad.html) | 按完整料号与配置获取机械件 CAD |
| `cadenas-partcommunity` | [PARTcommunity manufacturer-certified CAD content](https://partsolutions.com/partcommunity/) | 制造商认证零部件 CAD 检索 |
| `robodk-library` | [Robot Library](https://robodk.com/library) | 机器人、机构、工具与工作站资源入口 |
| `robodk-simulation` | [Robot Simulation and Programming](https://robodk.com/simulation) | 资源库类别、模型导入与仿真流程 |
| `robodk-mechanism` | [Create a Mechanism or a Robot](https://robodk.com/doc/en/General-Create-Mechanism-Robot.html) | 按每个运动部件建机构、设参数与逐轴验收 |
| `robodk-api` | [Python API documentation](https://robodk.com/doc/en/PythonAPI/robodk.html) | JointPoses、ObjectLink、JointLimits 等接口入口 |
| `robodk-machining` | [Robot Manufacturing documentation](https://robodk.com/doc/en/Robot-Machining.html) | 曲线提取及对象 STL 保存能力 |
| `robodk-terms` | [Terms of Use (page: September 2026)](https://robodk.com/terms-of-use) | 服务、材料和第三方内容使用条件 |
| `robodk-eula` | [End User License Agreement](https://robodk.com/license-agreement) | 软件与文档许可入口 |
| `freecad-features` | [Feature list / parametric modeler](https://www.freecad.org/features.php) | 约束草图和参数化建模工具依据 |
