# 多 Agent 安装与调用指南

本 Skill 遵循标准 `SKILL.md`（YAML frontmatter + 目录式资源），不依赖特定厂商的专有工具 API。所有脚本均以 `SKILL.md` 所在目录定位母版与资源，复制到任意机器后可直接使用。

## 一键安装脚本

在 Skill 源目录执行 `python scripts/install_skill.py --agent <agent> [--scope project --project <项目根目录>] [--force]`：

| Agent | `--agent` 参数 | 用户级目录 | 项目级目录 | 手动触发方式 |
| --- | --- | --- | --- | --- |
| Kimi Code | `kimi` | `~/.kimi-code/skills/` | `.kimi-code/skills/` | `/skill:robim-process-platform` |
| Kimi Code / 通用标准 | `agents` | `~/.agents/skills/` | `.agents/skills/` | 自动匹配或 `/skill:robim-process-platform` |
| 腾讯 WorkBuddy | `workbuddy` | `~/.workbuddy/skills/` | `.workbuddy/skills/` | 对话中说“使用 robim-process-platform 技能” |
| 豆包 MarsCode / Trae | `trae` | `~/.trae/skills/`（中文版自动识别 `~/.trae-cn/skills/`） | `.trae/skills/` | 技能面板或自然语言描述需求 |
| OpenAI Codex | `codex` | `~/.codex/skills/` | `.codex/skills/` | `$robim-process-platform` |
| Claude Code | `claude` | `~/.claude/skills/` | `.claude/skills/` | `/robim-process-platform` |

也可用 `--target-dir <自定义skills目录>` 指定其他 Agent 的扫描目录，或用 `--mode link` 建立目录链接（Windows 需开启开发者模式，默认 `copy` 更稳妥）。

## Agent 执行约定

1. **路径基准**：文档中的 `scripts/...`、`references/...`、`assets/...` 均相对于本 `SKILL.md` 所在目录；在 Kimi Code 中该目录即 `${KIMI_SKILL_DIR}`。进入生成的客户项目后，路径相对于项目根目录。
2. **按需读取**：先读 `SKILL.md`，仅在进入对应阶段时读取一份参考文档（资产建模 / 工艺定义 / 工艺包开发 / 交付），不要一次性读入全部源码或大型 JSON。
3. **浏览器验收**：优先使用当前 Agent 自带的浏览器工具（如 Kimi Code 内置浏览器）打开 `http://localhost:4174` 验证规划与回放；无浏览器工具时明确标注“运动与干涉未验证”，不得伪造通过结论。
4. **文件编码**：`SKILL.md`、脚本模板和 JSON 一律使用 UTF-8（无 BOM）。Windows 终端运行 Python 出现中文乱码时，设置 `PYTHONIOENCODING=utf-8`。
5. **安全边界**：不自动上传程序、不连接或驱动真实机器人；覆盖已有安装目录或母版资产前必须确认 `--force` / `--overwrite` 意图。
6. **平台只部署一次**：首次项目初始化时按[平台部署、复用与发布闭环](platform-deployment.md)定位或拉取平台源码、执行一次环境配置并写入 `delivery/platform-lock.json`。后续调用只复用锁定源码，不重新下载、复制或切换到 Release EXE。
7. **调试优先源码**：Skill 先生成和修改工艺包、场景包及测试数据，再在锁定源码平台中通过浏览器完成规划与回放；只有验证记录完整后，才生成 `*.station.zip` 或构建独立 Release。
