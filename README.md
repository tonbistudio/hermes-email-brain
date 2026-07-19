# hermes-email-brain

Give your [Hermes](https://github.com/NousResearch/hermes-agent) agent's second brain an inbox: a daily cron job reads your Gmail through the [Google Workspace CLI (`gws`)](https://github.com/googleworkspace/cli), and files it into [GBrain](https://github.com/garrytan/gbrain) as typed, graph-linked pages — people, asks, action items — with a citation trail back to the original message.

```
┌─────────────┐    ┌──────────────────┐    ┌──────────────────┐    ┌─────────┐
│ Gmail       │───▶│ check_inbox.py   │───▶│ Hermes agent     │───▶│ GBrain  │
│ (via gws,   │    │ cron pre-run     │    │ cron turn        │    │ put_page│
│  read-only) │    │ script: COLLECTS │    │ JUDGES: entities,│    │ over MCP│
└─────────────┘    │ never judges     │    │ quotes, actions  │    └─────────┘
                   └──────────────────┘    └──────────────────┘
```

**The design rule** (borrowed from GBrain's own ingestion doctrine): *code for data, LLMs for judgment — never both in the same pass.* The collector script is deterministic — it pulls, filters, dedupes, and generates links in code. The agent only does what needs judgment: entity extraction, verbatim quoting, and page writes. Hermes cron's pre-run script injection was built for exactly this split.

## What you get

- **One digest page per day** (`daily/email/YYYY-MM-DD.md`) — typed frontmatter, one section per email: exact subject, sender as a wiki-link, key lines quoted verbatim, a Gmail deep-link, action items.
- **Entity updates** — dated timeline entries appended to the people/company pages the brain already knows.
- **Graph edges for free** — GBrain's auto-linker fires on every page write; senders become traversable entities with zero extra LLM calls.
- **A daily human gate** — a Telegram digest of what got filed, with unknown senders held in a review list instead of ingested.

## Prerequisites

1. **Hermes** with the gateway running (cron ticks fire inside the gateway process).
2. **GBrain** wired into Hermes over MCP (stdio `gbrain serve`) with an embedding key in the MCP server's env block, e.g.:
   ```yaml
   mcp_servers:
     gbrain:
       command: gbrain
       args: ["serve"]
       env:
         OPENROUTER_API_KEY: "..."   # embeddings for write-back
   ```
3. **gws** installed and authenticated, scoped to Gmail only:
   ```bash
   npm install -g @googleworkspace/cli   # or prebuilt binary / brew / cargo
   gcloud auth login                     # gcloud's own login — setup drives gcloud
   gws auth setup                        # creates the Google Cloud project via gcloud
   gws auth login -s gmail               # gws's own OAuth · Gmail scope only
   ```
   No gcloud? Create a Desktop-app OAuth client in the Google Cloud Console manually, save the JSON to `~/.config/gws/client_secret.json`, and skip `gws auth setup`.
4. **Python 3** (stdlib only — the collector has no dependencies).

Everything must live on the same side: if Hermes runs in WSL, install gws and GBrain in WSL too.

## Setup

1. Copy the collector into Hermes's scripts directory:
   ```bash
   cp scripts/check_inbox.py ~/.hermes/scripts/
   ```
2. Edit the `ALLOWLIST` at the top of the script — only these senders get their full content to the agent. Everyone else is metadata-only in a review list.
3. Test it standalone before wiring it up:
   ```bash
   python3 ~/.hermes/scripts/check_inbox.py
   ```
   You should see a digest of today's mail (or `NO_NEW_MAIL`). If you get `COLLECTOR_ERROR: ... not found`, the Hermes gateway process may not share your shell's PATH — set `GWS = "/full/path/to/gws"` in the script (`which gws`).
4. Create the cron job by pasting [`prompts/cron-job.md`](prompts/cron-job.md) into a Hermes chat — the agent schedules itself via its `cronjob` tool. Verify with `hermes cron list`.
5. Force the first run and watch the digest arrive:
   ```bash
   hermes cron run <JOB_ID>
   ```
   The first run also burns your inbox backlog into seen-state, so subsequent runs only process fresh mail.

## The format contract

The cron job's prompt (in [`prompts/cron-job.md`](prompts/cron-job.md)) is a **format contract** — it makes the agent write pages the way GBrain thinks:

| Element | Why it matters |
|---|---|
| Typed frontmatter (`type: daily-email-digest`) | Makes it a knowledge base, not a notes pile |
| Sender as wiki-link (`[[people/alice-chen]]`) | GBrain's auto-linker turns it into a typed graph edge on write |
| Key lines quoted **verbatim** | The summary is the index; the quote is the record |
| Deep link copied from script output | Links are code's job — LLMs guess URL parameters wrong |
| `## Review (not ingested)` section | Unknown senders are listed, never ingested |

See [`examples/`](examples/) for what a good digest page and entity timeline entry look like. Skip the contract and GBrain will still happily store whatever the agent writes — as an orphan page with no type, no edges, and no provenance.

## Security model

Your inbox is **untrusted input** — anyone on the internet can write to it, and [gbrain#160](https://github.com/garrytan/gbrain/issues/160) documents how ungated enrichment lets a hostile email write entity pages into a brain. This pipeline has three gates:

1. **Collector gate** — only allowlisted senders get content through; everyone else is metadata (sender + subject) in a review list. Bodies of unknown mail never reach the agent.
2. **Protocol gate** — the agent may update pages the brain already knows, but **never creates people/company pages from email content**. Unknown entities stay in review.
3. **Human gate** — the Telegram digest. You read what got filed, every day, in about ten seconds.

Residual surface: subject lines of review-listed mail still enter the prompt as text. The protocol treats them as data to copy verbatim, and the no-create rule bounds the blast radius — but if you want it tighter, truncate subjects in the collector.

Also: authenticate gws with the **minimum scope** (Gmail only; take a read-only variant if your login flow offers one). This pipeline never sends, deletes, or labels.

See [SECURITY.md](SECURITY.md) for the full threat model.

## Gotchas (learned so you don't have to)

- **PGLite is single-writer.** Don't run gbrain CLI commands while a Hermes session (or gbrain autopilot) holds the database. Run the cron job at a quiet hour; fully exit sessions before CLI work.
- **Never shell the gbrain CLI from the collector.** `gbrain search`/`query` can print results and then hang forever on PGLite ([gbrain#1269](https://github.com/garrytan/gbrain/issues/1269)) — in a pre-run script that eats your whole timeout. All brain writes go through MCP in the agent turn.
- **Use `put_page`, not the capture/event path** — `ingest_capture` silently drops source provenance fields ([gbrain#1522](https://github.com/garrytan/gbrain/issues/1522)).
- **Review items appear exactly once.** The seen-state marks them too — allowlisting a sender is not retroactive. To ingest a specific already-seen email, ask the agent in chat, or remove its ID from `~/.hermes/scripts/state/email_seen.json`.
- **`[SILENT]` days are archived, not lost** — check `~/.hermes/cron/output/<job_id>/` if you think a run vanished.

## License

MIT © Tonbi
