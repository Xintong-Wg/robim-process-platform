# 标准场景拓扑：可选搬运上下料 + 工艺过程

团队业务统一遵循“**搬运上下料（可选） + 工艺过程**”范式。搭建新场景时优先实例化骨架，再替换设备资产与工艺策略，不要从零推导工件流转。

## 内置拓扑模板

生成项目时传入 `--template <id>`（可与 `--asset-id` 组合）：

```text
python scripts/init_project.py --destination <目录> --name <项目名> --template gantry-handling-process --asset-id <设备ID>
```

| 模板 ID | 适用构型 | 节点序列 |
| --- | --- | --- |
| `fixed-station-process` | 单机器人 + 固定工艺台 | `handling(上料,可选) → process → handling(下料,可选)` |
| `gantry-handling-process` | 桁架/地轨上下料 + 独立工艺机器人 | `handling(桁架上料) → process → waiting(工艺机等待) → handling(桁架下料)` |
| `external-axis-process` | 工艺机器人 + 地轨/变位机等外部轴 | `handling(可选) → process(工位A) → waiting(外部轴换位) → process(工位B) → handling(可选)` |

实例化后会在项目流程库创建“工艺骨架 / …”分类、v1 流程版本和示例工件。无搬运需求时，直接删除首尾 `handling` 节点，或将 `process` 节点作为唯一起始节点。

## 工件流转与区域锁约定

1. **工件定位**：工件初始位置放在上料位或工艺台；`handling` 节点的 `pickupOffsetMm` / `placeOffsetMm` 决定每次转运后的工件位姿，后续工艺节点的路径基于最新工件位置计算。
2. **区域互锁**：同一时刻同一区域只允许一个运动工序。默认区域为 `搬运区` / `工艺区`（新工艺包通过 `defaults.zone` 声明，如 `打磨区`）；跨设备共享的上下料台应显式指定相同 `zone` 或 `interferenceZoneId`。
3. **双机节拍**：当搬运设备与工艺设备不是同一机器人时，在工艺结束后插入 `waiting` 节点并继承工艺机器人 TCP，防止搬运设备进入时与工艺机器人干涉。
4. **外部轴**：工艺段需要变位机/地轨配合时勾选 `useExternalAxes`；`waiting` 节点通过 `externalAxisOffsets` 驱动外部轴切换到下一工位。
5. **资产选型**：骨架只定义角色，不绑定具体品牌型号。按 [模型资产红线](asset-ingestion.md) 导入或新建 URDF/参数化设备，并确认法兰工具 TCP 后，再在工艺配置中点击“下发”自动匹配机器人与 TCP。
