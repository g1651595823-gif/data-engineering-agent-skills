# 中文支持设计说明

## 背景与目标

为 `data-engineering-agent-skills` 增加中文阅读与安装体验，同时保留英文作为 GitHub 默认入口与 Agent 默认发现文件。

成功标准：

- 中文用户可通过 `README.zh-CN.md` 完成安装与使用。
- 每个 Skill 提供完整可执行的 `SKILL.zh-CN.md`。
- 安装器支持 `--lang zh-CN`，将中文 Skill 安装为 Agent 可发现的 `SKILL.md`。
- 英文默认路径与现有 CI 行为保持兼容。

## 推荐方案

并列中文文件 + 安装语言开关：

- `README.md` / `README.zh-CN.md`
- `skills/<name>/SKILL.md` / `SKILL.zh-CN.md`
- `./scripts/install.sh --lang zh-CN ...`

首版不同时翻译 `references/`；中文 Skill 继续链接英文参考文档。

## 详细设计

### 安装器

- 新增 `--lang en|zh-CN`，默认 `en`
- `zh-CN`：复制 skill 目录后，用 `SKILL.zh-CN.md` 覆盖目标 `SKILL.md`
- 缺失中文文件时失败，不静默回退

### 校验

- 每个 skill 必须同时存在英文与中文 SKILL 文件
- 两者均检查 frontmatter、Safety、敏感信息
- 中文 `description` 可含中文触发词；`name` 与目录名一致

### 文档维护

- 英文 README 顶部提供中文链接
- CONTRIBUTING / AGENTS 要求中英 Skill 同步更新
