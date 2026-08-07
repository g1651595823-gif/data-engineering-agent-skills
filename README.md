# Data Engineering Agent Skills

[English](README.md) | [中文](README.zh-CN.md)

**Production-grade agent workflows for Spark, Hive, and data pipelines.**

This repository provides five portable skills for Cursor, Claude Code, and Codex. They turn common data-engineering work into evidence-first workflows with explicit safety boundaries:

- **Review a data pipeline:** inspect a fixed Spark or SQL diff for correctness, join cardinality, partition, idempotency, and production risk.
- **Investigate data quality:** separate null keys, true duplicates, join amplification, and grain mistakes, then trace the first bad transformation or partition.
- **Debug Spark on YARN:** collect bounded, read-only evidence from explicitly configured ResourceManager, Spark, and ApplicationMaster endpoints.
- **Plan a safe backfill:** define scope, dry-run gates, batching, validation, stop conditions, and rollback without starting a write.
- **Prepare a production data change:** write a platform-neutral change request covering schema, lineage, rollout, validation, monitoring, and rollback.

## Install

Start from a local checkout of this repository. Install all five skills into a project:

```bash
# English (default): Agent loads SKILL.md
./scripts/install.sh --agent cursor --target /path/to/project --all
./scripts/install.sh --agent claude --target /path/to/project --all
./scripts/install.sh --agent codex --target /path/to/project --all

# Chinese: install SKILL.zh-CN.md as the Agent-discoverable SKILL.md
./scripts/install.sh --agent cursor --target /path/to/project --all --lang zh-CN
```

The commands copy skills to `.cursor/skills/`, `.claude/skills/`, or `.agents/skills/` under the target. Existing skill directories are not overwritten unless `--force` is supplied. To install one skill, replace `--all` with `--skill <name>`.

Chinese users can also read [README.zh-CN.md](README.zh-CN.md) and each skill's `SKILL.zh-CN.md` without changing the Agent language.

## Read-only Spark/YARN example

The bundled diagnostic CLI performs HTTP `GET` requests only. ResourceManager endpoints must be supplied explicitly:

```bash
python3 skills/debug-spark-yarn/scripts/query_yarn_app.py \
  --app application_1700000000000_0042 \
  --rm https://rm.example.test:8088 \
  --timeout 10
```

It does not kill applications, change queues, alter cluster configuration, or submit jobs. Review and redact its bounded output before sharing because cluster responses and logs can still contain sensitive data.

## Safety principles

- Default to read-only inspection, bounded queries, and planning.
- Require explicit scope and confirmation before any external or irreversible write.
- Never guess endpoints, credentials, data semantics, lineage, or runtime evidence.
- Use fictional examples and redact credentials, internal infrastructure, proprietary identifiers, and sensitive records.
- Treat generated findings and plans as review aids, not automatic approval to deploy or mutate data.

## Requirements and limitations

- The installer and bundled CLI require Python 3.9 or newer; the shell wrapper requires Bash.
- The skills are Markdown workflows interpreted by the selected agent. Actual tool access and behavior depend on that agent, its version, and the permissions available in the target environment.
- The Spark/YARN CLI targets standard YARN ResourceManager REST responses, Spark REST endpoints exposed through a reachable tracking URL, and accessible ApplicationMaster logs. Authentication, proxies, custom gateways, disabled APIs, incompatible response changes, and log-retention policies may prevent collection.
- No ResourceManager endpoint is built in, and the CLI does not bypass authentication or network controls.
- The repository does not claim compatibility with every Spark, Hive, Hadoop, vendor, or distribution version. Validate each workflow against a non-production or otherwise bounded environment before relying on it operationally.

## Validate

```bash
python3 scripts/validate_skills.py
python3 -m unittest discover -s tests -v
bash -n scripts/install.sh
```

See [CONTRIBUTING.md](CONTRIBUTING.md) before proposing a skill change and [SECURITY.md](SECURITY.md) before reporting exposed credentials or private infrastructure.
