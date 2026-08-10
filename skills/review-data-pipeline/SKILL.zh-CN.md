---
name: review-data-pipeline
description: 审查 Spark、SQL 与数据流水线变更的正确性、数据质量、性能、幂等性与生产风险。在用户要求代码审查、CR、review MR/PR、审查数据任务、Spark/SQL 变更或上线安全性时使用。
---

# 审查数据流水线

[English](SKILL.md) | 中文

以证据优先、风险优先的方式审查数据流水线变更。先关注会导致错数、漏数、重数、延迟或不可恢复写入的缺陷，再讨论可维护性与风格。

## 必需输入

审查前必须固定审查点并拿到精确 diff：

- base 与 head 的 commit、tag 或分支；
- merge base 与 head commit；
- 某个具体 commit；或
- 用户提供的完整 patch。

若审查点不明确，先请用户选定。不要在未记录当前 commit/diff 的情况下审查不断变化的工作区。除改动文件外，只读取理解行为所需的最小上下文：周边代码、schema、测试与配置。

若没有 diff 或固定审查点，停止并索取。不要仅凭文件名、任务描述或工单臆测变更内容。

## 审查优先级

始终按此顺序审查并报告：

1. 数据正确性与事故风险。
2. 粒度、主键、Join 基数与重复。
3. 时间、时区与分区。
4. 幂等性与重跑。
5. 性能与资源风险。
6. 可观测性与最小验证计划。

使用 [references/review-checklist.md](references/review-checklist.md) 引导审查。只应用与本次 diff 相关的检查项；清单本身不是缺陷证据。

## 证据规则

- 每条 Finding 必须有 diff 与相关仓库上下文支撑。
- 引用最窄可用的文件路径与行号、函数、查询块或配置键。
- 说明从变更代码到影响的具体执行路径。
- 区分观察事实与假设；通过读代码或提出聚焦问题消解假设。
- 不要编造运行时统计、表属性、键唯一性、调度行为或业务语义。
- 证据不足时，记录开放问题或验证缺口，而不是 Finding。
- 除非本次变更新暴露或加重了既有缺陷，否则不要把既有问题当作本次 Finding；若提及，需明确标注。

## 严重级别

- `Critical`：可能导致实质性错数、破坏性/不可恢复写入、严重丢数或大范围生产故障，合并前必须修复。
- `Major`：存在重要的正确性、可靠性、扩展性或可运维缺陷，合并前应修复。
- `Minor`：有限改进项，当前不威胁正确性或安全运行。

不要抬高严重级别。风格偏好除非已证明会造成维护或运维风险，否则不是 Finding。

## 输出格式

先写 `## Findings`。按 `Critical` → `Major` → `Minor` 排序，同级别内保持审查优先级。

每条 Finding 使用如下结构：

```text
### [Critical|Major|Minor] <简明标题>
- Location: `<path>:<line-range>` — `<符号或查询块>`
- Impact: <具体的数据、用户、运维或资源后果>
- Evidence: <diff 与周边代码证明了什么>
- Recommendation: <最小可行修复>
- Confidence: High | Medium | Low
```

不要省略字段。证据不足的低置信担忧通常应进入开放问题，而不是 Finding。

若无 Finding，写 `No findings.`，不要声称变更无风险。

Findings 之后必须包含：

1. `## Open Questions` — 可能改变审查结论的未决事实，或 `None.`
2. `## Patch Summary` — 3–5 条简述本次变更。
3. `## Validation Plan` — 合并前最小可执行验证。
4. `## Residual Risks` — 现有证据未能消除的相关风险。
5. `## Recommendation` — `Merge`、`Merge after fixes` 或 `Do not merge`。

完整示例见 [references/examples.md](references/examples.md)。

## Related Skills

- 线上行数、重复、空键或 Join 放大类事故：`investigate-data-quality`。
- YARN 上应用失败、被杀或卡住：`debug-spark-yarn`。
- 历史分区修复或重算规划：`plan-safe-backfill`。
- 覆盖 schema、发布与回滚的生产变更说明：`prepare-production-data-change`。

## Safety

审查默认只读，除非用户另行要求修改。审查过程中不得执行数据写入、部署、回刷、破坏性命令或昂贵的无界查询。优先静态检查与既有测试结果。提出验证查询前，必须按分区或小样本限定范围，并说明可能成本与数据暴露。引用证据时脱敏凭证、连接串、个人数据与专有信息。
