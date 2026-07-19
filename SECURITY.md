# Security model

This pipeline connects an agent that can write to a knowledge base with a feed
that **anyone on the internet can write to** (your inbox). Treat every inbound
email as untrusted input — including its subject line.

## Threat

A hostile email that manipulates the agent into writing attacker-controlled
content into your brain (data poisoning), or into acting on injected
instructions. This is not hypothetical: [gbrain#160](https://github.com/garrytan/gbrain/issues/160)
documents GBrain's own ungated enrichment path creating people/company pages
from arbitrary text, with a hostile email as the named attack shape.

## Defenses (layered)

1. **Collector gate** (`scripts/check_inbox.py`): only allowlisted senders get
   message bodies into the agent prompt. Unknown senders are reduced to
   metadata (sender, subject, date, link) in a REVIEW list. Noise senders
   (`noreply@`, etc.) are dropped in code before any model sees them.
2. **Protocol gate** (`prompts/cron-job.md`): the agent may update entity pages
   the brain already has, but never creates people/ or companies/ pages from
   email content. Review items are copied verbatim as data, never acted on.
3. **Human gate**: the delivery digest (e.g. Telegram) lists everything filed
   and everything held for review, daily. You are the final reviewer.

## Residual surface

- **Subject lines** of review-listed mail still enter the prompt as text.
  The no-create rule bounds what a successful injection could do; truncating
  subjects in the collector shrinks the surface further.
- **Allowlisted senders are trusted** — their full content reaches the agent.
  Allowlist people, not domains, and remember a compromised correspondent
  account inherits that trust.

## Least privilege

- Authenticate gws with the **Gmail scope only** (`gws auth login -s gmail`);
  take a read-only variant if offered. This pipeline never sends, deletes, or
  labels mail.
- The brain repo will contain email content. Keep it on a **private remote**.
- The collector runs unsandboxed inside the Hermes gateway (as your user):
  treat `~/.hermes/scripts/` like any other auth-bearing location.

## Reporting

Found a hole in this pipeline's design? Open an issue. For vulnerabilities in
GBrain, Hermes, or gws themselves, report upstream.
