# Security Policy

## Report privately

Do not open a public issue, discussion, or change request for a suspected vulnerability or accidental disclosure. This includes credentials, tokens, private endpoints, internal infrastructure, proprietary identifiers, personal data, or sensitive log content.

The repository does not yet publish a canonical repository URL or security email address. Before public release, maintainers must enable and verify GitHub private vulnerability reporting so reporters can use the repository's **Security → Report a vulnerability** flow (GitHub Security Advisories). This is a release-blocking configuration item.

Until that private channel exists, do not post sensitive details publicly. Contact a maintainer through an already trusted private channel and ask for an approved reporting path without including the sensitive payload in the first message. This document intentionally does not invent an account name, URL, or email address.

## Include in a report

After a private channel is confirmed, provide:

- the affected file, skill, script, version, or commit;
- the type and potential impact of the exposure or vulnerability;
- minimal reproduction steps using redacted or fictional values;
- whether the information may already be present in Git history, packages, logs, or installed copies; and
- a safe way to coordinate follow-up.

Do not attach live credentials or unnecessary production data. If a credential may be real, revoke or rotate it through the owning system's established process rather than testing it.

## Maintainer response

Maintainers should acknowledge the report privately, minimize further disclosure, preserve only necessary evidence, assess affected history and distributed artifacts, and coordinate remediation before publishing details. Removing a secret from the latest revision is not sufficient if it remains valid or exists in Git history; rotation and an exposure assessment are still required.
