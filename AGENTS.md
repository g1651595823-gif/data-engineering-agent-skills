# Agent Instructions

These instructions apply to automated agents working in this repository.

## Canonical content

`skills/` is the only source of truth for skill content. Edit `skills/<name>/` directly, including both `SKILL.md` and `SKILL.zh-CN.md` when a workflow changes. Do not create or maintain separate Cursor, Claude Code, or Codex copies in the repository; `scripts/install_skills.py` installs the canonical files into agent-specific directories. Use `--lang zh-CN` when Chinese should become the Agent-discoverable `SKILL.md`.

## Required workflow

Before changing files, record the repository status and run:

```bash
python3 scripts/validate_skills.py
python3 -m unittest discover -s tests -v
bash -n scripts/install.sh
```

After changing files, run the same checks, any repository-configured lint, and temporary-directory installation checks for every affected agent. Inspect the final diff and keep changes within the requested scope.

Use generic names and fictional examples. Never add credentials, private endpoints, internal IP addresses, company infrastructure details, proprietary identifiers, real datasets, personal data, or unsupported compatibility claims.

## Safe defaults

Default to read-only inspection and planning. Keep queries and log output bounded. Do not deploy, submit or kill jobs, mutate data, alter infrastructure, overwrite user files, or perform another external write unless the user explicitly requests that exact action and its scope is clear. Do not bypass authentication, authorization, network controls, or safety checks.

When evidence is missing, label the unknown or ask a focused question. Do not invent runtime results, schema semantics, platform support, lineage, rollback capability, endpoints, or credentials.
