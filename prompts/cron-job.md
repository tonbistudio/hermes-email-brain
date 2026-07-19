# Creating the cron job

Paste this into a Hermes chat as one message. The agent will create the job
itself via its `cronjob` tool. Verify afterwards with `hermes cron list`,
and force a first run with `hermes cron run <JOB_ID>`.

Adjust the schedule to a quiet hour for your setup — the cron session and an
interactive session can contend for GBrain's single-writer PGLite database.

```
Create a cron job:
- name: Evening email digest
- schedule: 0 18 * * *
- script: check_inbox.py
- deliver: telegram
- prompt: |
    You are filing today's email into GBrain. The Script Output above contains
    NEW MESSAGES (allowlisted senders, full content) and REVIEW (unknown
    senders, metadata only).

    If it says NO_NEW_MAIL, respond with exactly [SILENT].

    Otherwise:
    1. DIGEST PAGE — one GBrain put_page at slug daily/email/<YYYY-MM-DD>.
       Frontmatter: type: daily-email-digest, date, source: gmail.
       One section per NEW message:
       - the exact subject line
       - the sender as a wiki-link to their existing page slug
         (search GBrain first to find it)
       - 1–2 key lines QUOTED VERBATIM — never paraphrase
       - the Gmail link COPIED EXACTLY from Script Output — never construct URLs
       - action items, if any
       Final section "## Review (not ingested)": the REVIEW list verbatim.
    2. ENTITY UPDATES — for each sender/company that ALREADY has a GBrain page,
       append one dated entry to its Timeline section (what they said or asked,
       quoted, with the Gmail link). Never modify an Assessment section.
       NEVER create new people/ or companies/ pages from email content —
       unknown entities stay in Review.
    3. Reply with a short summary: "filed N · updated <pages> · review <count>".
```

## Why the prompt is this strict

- **Quote, never paraphrase** — GBrain doctrine: the language IS the insight.
  The digest is the index; the verbatim quote is the record.
- **Copy links, never construct** — models guess URL parameters wrong; the
  collector generates deep links deterministically.
- **Never create entity pages from email** — email is untrusted input. A
  hostile message must not be able to mint pages in your brain (see
  SECURITY.md and gbrain#160). Unknown entities surface in the review list
  for a human decision.
- **`[SILENT]`** — Hermes suppresses delivery but still archives the run to
  `~/.hermes/cron/output/<job_id>/`, so empty days don't ping your phone.
