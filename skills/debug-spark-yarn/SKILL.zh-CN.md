---
name: debug-spark-yarn
description: 通过只读的 ResourceManager、Spark REST 与 ApplicationMaster 日志诊断 YARN 上的 Spark 应用。在用户给出 application_ ID / YARN URL，或要排查运行中、失败、被杀、卡住的 Spark 任务时使用。
---

# 排查 YARN 上的 Spark

[English](SKILL.md) | 中文

使用附带的标准库 CLI，从 YARN ResourceManager 以及可用的 Spark UI、ApplicationMaster 日志收集有界证据。

## 必需输入

查询前收集：

1. YARN application ID（如 `application_1700000000000_0042`），或包含该 ID 的 YARN UI URL。
2. 由用户或环境提供的一个或多个 ResourceManager Web 端点。

永远不要猜测 ResourceManager。用可重复或逗号分隔的 `--rm`，或逗号分隔的环境变量 `YARN_RESOURCE_MANAGERS` 显式配置。

## 运行诊断

在本 Skill 目录下：

```bash
python3 scripts/query_yarn_app.py \
  --app application_1700000000000_0042 \
  --rm rm-a.example.test:8088 \
  --rm https://rm-b.example.test:8090 \
  --timeout 10
```

基于环境的 HA 配置：

```bash
export YARN_RESOURCE_MANAGERS="rm-a.example.test:8088,https://rm-b.example.test:8090"
python3 scripts/query_yarn_app.py --app application_1700000000000_0042
```

CLI 按顺序探测已配置端点。每次请求使用 `--timeout`。仅通过 `http` 或 `https` 发送 HTTP GET，包括集群返回的 tracking 与 AM 日志 URL。

## 排查顺序

1. 解析 application ID，并探测显式配置的 ResourceManager。
2. 读取应用摘要：state、final status、diagnostics、progress、elapsed time、tracking URL、AM 日志 URL。
3. 对 `RUNNING` 应用，检查 Spark jobs 与活跃 stages。识别未完成任务、反复失败、当前操作，以及进度是否在推进。
4. 对已结束、`FAILED` 或 `KILLED` 应用，检查 diagnostics 与有界 AM `stdout`/`stderr` 摘录。优先最终完整 traceback 或异常链。
5. 关联 YARN 状态、Spark 执行状态与日志证据。不要仅凭退出码推断根因。

应用结束后若 Spark REST 不可用，使用保留或聚合的 AM 日志。若日志已过期，说明证据不可用，不要编造原因。

解读指南见 [references/diagnostic-guide.md](references/diagnostic-guide.md)。

## 必需输出

报告：

- **失败阶段：** 提交、资源分配、某个 Spark job/stage、executor 计算、输出提交或关闭。
- **异常类型：** 最终具体异常（如有）。
- **证据：** 相关状态字段、job/stage 计数，以及短且已脱敏的日志摘录。
- **下一步：** 一个有界验证或纠正动作。
- **未知项：** 缺失日志、不可达 API、保留期缺口或证据歧义。

区分确认事实与假设。不要粘贴完整应用响应或整段日志。

## Related Skills

- 任务已成功，但行数、粒度、空键或 Join 结果异常：`investigate-data-quality`。
- 对拟议修复做静态流水线/代码审查：`review-data-pipeline`。
- 根因明确后规划有界历史修复：`plan-safe-backfill`。
- 撰写修复的生产变更说明：`prepare-production-data-change`。

## Safety

本流程只读。不要杀应用、改队列、改集群配置、重启服务或提交任务。只使用用户或 `YARN_RESOURCE_MANAGERS` 显式提供的 ResourceManager；CLI 没有内置集群地址。将 tracking URL 与日志视为敏感信息：可能含用户名、token、连接串、SQL、路径与数据值。保持输出有界，依赖 CLI 基线脱敏，分享前再人工去掉剩余敏感/专有内容。不要绕过认证或网络控制。
