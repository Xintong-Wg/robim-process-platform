# 客户工艺方案

正文按 SKILL.md 的八项顺序。表格每行回答一个选择问题，图只配一句说明。初选方案也先对标、再展示推荐布局；尚未建站时用标明出处的参考图或标注为示意的布局图，不能称为项目截图。工程确认表、附件清单和运行记录不并入正文。

## 出稿前整理 `delivery/requirements.json`

- `competitors[]`：`name`（厂家及案例）、`approach`（工况、相关环节及做法）、`takeaway`（本项目借鉴什么、哪里不同）、`sourceId`。按[公司首轮检索表](../assets/competitors/companies.md)逐家查完并向表外扩展。逐一核实原页，所有相关案例去重后列全，不限数量。先列直接对标，再列可借鉴的局部工位，标明跨工艺差异；无关、无依据和未命中项不占正文。竞品指标只供对标，不能当本机能力。
- `sceneOverviews`：以场景 ID 为键，如 `{"cell-a":{"image":"delivery/images/cell-a.png","summary":"搬运臂将钢板送入翻转夹具，打磨臂依次处理两面自由边。"}}`。每个选中场景贴一张能看清工件、工位和物流关系的横向整站图。图片存入项目 `delivery/`，用项目相对路径。
- `processDefinition.steps`：按实际动作写短句。若原始步骤很细，在 `stepSummary` 数组另写 3–5 句，保留装夹、翻面、换刀、复检等影响质量或节拍的动作。
- `processDefinition.controlNote`：约 80–150 字，写出最关键的因果关系。例如：“转角减速时，磨具在同一区域停留更久，容易过磨。直段和转角分开设定进给与接触力，翻面后复核定位基准。首件分别测直段和转角的圆角半径，按图纸公差验收。”按实际工艺改写，不套用示例。
- `processDefinition.ranges[]`：`name`、`range`（上下限和单位）、`condition`（材料、规格、工具或工序）、`sourceId`。分清主轴转速、线速度与 TCP 进给；按工艺补切深、接触力、电流、气压等。没有进给概念的工艺改列对应速度。不从单个设定值推导区间。
- `processDefinition.parameterLibrary[]`：`name`（编号或配方名）、`condition`、`settings`（速度、进给及其他设定值，逐项带单位的短文本）、`check`（首件检查点）、`status`（`confirmed` 已确认、`sourced` 资料值、`assumption` 试调假设、`pending` 待确认）。每行一组实际可选的工况组合。优先核对现有参数库或工艺卡，注明未验证的自拟值；不要写成已导入平台。
- `processDefinition.usage`：一两句说明按哪些条件筛选、参数填到哪里、试件看什么、偏差时先调哪项。按实际界面写，不编造按钮。

## 节拍与引用

- `delivery/verification.json` 的 `cycleEstimate`：`scope` 写单件、整批或稳态出件间隔及起止点；`breakdown[]` 每行 `name`、`seconds`、`note`（计算依据或并行关系）；`valueSeconds` 为同口径总时长，`method` 写实测、仿真或估算依据，`bottleneck` 写瓶颈及改善方向，`limitations` 列未计入项。加工时间可按路径长度÷进给估算，统一秒；串行相加，并行按实际时间轴或关键路径计算。不得把空跑当作生产节拍。
- `delivery/engineering-basis.json` 的 `sources[]` 用 `id` 对应上文 `sourceId`，填 `title`、`url` 和 `checkedAt`。`decisions[]` 用 `sourceId`、`usage`、`pageOrClauseOrDrawing` 说明场景设计用了哪一部分。相同依据合并，不罗列无关链接。
- 草稿缺资料只点明具体缺口；正式出稿前补查来源、核对图文和参数，禁止以空表、虚构数字或无来源结论交付。工况不同的场景分别出稿，避免混用参数和节拍。
