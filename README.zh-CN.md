# Data Engineering Agent Skills

[English](README.md) | [中文](README.zh-CN.md)

**面向 Spark、Hive 与数据流水线的生产级 Agent 工作流。**

本仓库提供 5 个可移植 Skill，兼容 Cursor、Claude Code 与 Codex。它们把常见数据工程工作变成证据优先、安全边界明确的流程：

- **审查数据流水线：** 在固定审查点上检查 Spark/SQL 正确性、Join 基数、分区、幂等与生产风险。
- **排查数据质量：** 区分空键、真重复、Join 放大与粒度错误，定位首个坏变换或坏分区。
- **排查 YARN 上的 Spark：** 从显式配置的 ResourceManager、Spark 与 ApplicationMaster 端点收集有界只读证据。
- **规划安全回刷：** 定义范围、dry-run 门禁、分批、验证、停止条件与回滚，默认不开始写入。
- **准备生产数据变更说明：** 撰写平台无关的 change request，覆盖 schema、血缘、发布、验证、监控与回滚。

## 安装

先 clone 本仓库，再安装到目标项目：

```bash
# 英文（默认）：Agent 加载 SKILL.md
./scripts/install.sh --agent cursor --target /path/to/project --all
./scripts/install.sh --agent claude --target /path/to/project --all
./scripts/install.sh --agent codex --target /path/to/project --all

# 中文：把 SKILL.zh-CN.md 安装为 Agent 可发现的 SKILL.md
./scripts/install.sh --agent cursor --target /path/to/project --all --lang zh-CN
./scripts/install.sh --agent claude --target /path/to/project --all --lang zh-CN
./scripts/install.sh --agent codex --target /path/to/project --all --lang zh-CN
```

命令会复制到目标下的 `.cursor/skills/`、`.claude/skills/` 或 `.agents/skills/`。默认不覆盖已有同名 Skill，除非加 `--force`。只装某一个时，用 `--skill <name>` 替代 `--all`。

也可以只阅读各 Skill 目录下的 `SKILL.zh-CN.md`，不必改安装语言。

## 只读 Spark/YARN 示例

附带诊断 CLI 只发 HTTP `GET`。ResourceManager 端点必须显式提供：

```bash
python3 skills/debug-spark-yarn/scripts/query_yarn_app.py \
  --app application_1700000000000_0042 \
  --rm https://rm.example.test:8088 \
  --timeout 10
```

它不会杀应用、改队列、改集群配置或提交任务。分享前请审阅并脱敏输出，因为集群响应与日志仍可能含敏感信息。

## 安全原则

- 默认只读检查、有界查询与规划。
- 任何外部或不可逆写入前，要求明确范围与确认。
- 不要猜测端点、凭证、数据语义、血缘或运行时证据。
- 使用虚构示例，并脱敏凭证、内部基础设施、专有标识与敏感记录。
- 将生成结果视为评审辅助，不是自动批准部署或改数。

## 要求与限制

- 安装器与 CLI 需要 Python 3.9+；Shell 包装需要 Bash。
- Skill 是由所选 Agent 解释的 Markdown 工作流；实际工具权限取决于 Agent、版本与目标环境。
- Spark/YARN CLI 面向标准 YARN ResourceManager REST、可通过 tracking URL 访问的 Spark REST，以及可访问的 ApplicationMaster 日志。认证、代理、自定义网关、禁用 API、不兼容响应与日志保留策略都可能导致收集失败。
- 没有内置 ResourceManager，也不绕过认证或网络控制。
- 不声称兼容所有 Spark/Hive/Hadoop 发行版。上线前请在非生产或有界环境验证。

## 校验

```bash
python3 scripts/validate_skills.py
python3 -m unittest discover -s tests -v
bash -n scripts/install.sh
```

贡献前请阅读 [CONTRIBUTING.md](CONTRIBUTING.md)；报告凭证或私有基础设施暴露请遵循 [SECURITY.md](SECURITY.md)。
