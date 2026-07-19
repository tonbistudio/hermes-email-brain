# Entity update example

What the agent appends to an existing person page (e.g. `people/alice-chen.md`),
in its Timeline section — one dated line, quoted, with the source link.
It never touches a human-written Assessment section, and it never creates
new person/company pages from email.

```markdown
## Timeline
- 2026-07-15 — email: legal needs the data-handling appendix before signing;
  asked for it by Friday. ([Gmail](https://mail.google.com/mail/u/0/#inbox/197f2ab3c4d5e6f7))
```

## The contrast — why the format contract matters

The same email filed as a free-form summary:

```markdown
# Email summary
Alice from Acme emailed about the security review — legal needs
some documents before they can sign.
```

GBrain stores this happily — as an orphan: no type, no graph edges, no
provenance. `graph-query` on Alice shows nothing. The contract version shows
`daily/email/2026-07-15 —mentions→ alice-chen` because GBrain's auto-linker
fires on every page write when there's a wiki-link to resolve.
