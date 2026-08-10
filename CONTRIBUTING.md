# Contributing

Contributions should keep the repository portable, evidence-first, and safe to publish.

## Skill design

- Use a generic, kebab-case skill directory name that describes a reusable task rather than an organization, product deployment, team, or internal platform.
- Keep the frontmatter `name` identical to the directory name and write a specific `description` that explains both capability and trigger conditions.
- Provide both `SKILL.md` (English) and `SKILL.zh-CN.md` (Chinese). Keep the workflows equivalent; Chinese descriptions may include Chinese trigger phrases.
- Put canonical skill content under `skills/<name>/`. Do not maintain agent-specific copies elsewhere.
- Use fictional domains, application IDs, datasets, people, metrics, and incidents in all documentation, fixtures, and tests. Reserved examples such as `example.test` and names such as `analytics.fact_orders_daily` are preferred.
- State required inputs, evidence standards, unknowns, output shape, and limitations. Do not claim support for platforms or versions that have not been tested.
- Include a `## Related Skills` section that routes to sibling skills when the task changes (for example, diagnosis → backfill plan, or runtime failure → data-quality investigation).
- When changing a skill workflow, update English and Chinese skill files in the same change.

## Safety boundaries

Every `SKILL.md` and `SKILL.zh-CN.md` must include a `## Related Skills` section and a `## Safety` or `## 安全` section. Default to read-only investigation or planning. Any workflow that can write data or change external state must:

1. separate planning or dry-run behavior from execution;
2. make the exact affected scope visible;
3. require explicit user authorization at the point of the write;
4. define bounds, stop conditions, validation, and rollback where applicable; and
5. avoid bypassing authentication, authorization, network controls, or organizational policy.

Never contribute credentials, tokens, personal data, private hostnames or IP addresses, cluster identifiers, real table names, proprietary lineage, internal repository paths, company names, or details that reveal company infrastructure. General technology names are acceptable when they are necessary to explain a portable workflow.

## Tests and validation

Add or update focused `unittest` coverage for executable behavior. For a workflow-only change, exercise at least one fictional scenario and verify that the expected risk, boundary, or output requirement is present.

Run the repository checks before and after a change:

```bash
python3 scripts/validate_skills.py
python3 -m unittest discover -s tests -v
bash -n scripts/install.sh
```

Also run any formatter, linter, or type checker configured by the repository at the time of the contribution. Validate installation in a temporary directory for every affected agent:

```bash
tmpdir="$(mktemp -d)"
./scripts/install.sh --agent cursor --target "$tmpdir/cursor" --all
./scripts/install.sh --agent claude --target "$tmpdir/claude" --all
./scripts/install.sh --agent codex --target "$tmpdir/codex" --all
./scripts/install.sh --agent cursor --target "$tmpdir/cursor-zh" --all --lang zh-CN
rm -rf "$tmpdir"
```

Inspect the final diff for accidental secrets, internal details, unrelated edits, and generated files before committing.

## Reporting sensitive findings

Do not open a public issue or change request for a suspected credential, private endpoint, or other exposure. Follow [SECURITY.md](SECURITY.md) instead.
