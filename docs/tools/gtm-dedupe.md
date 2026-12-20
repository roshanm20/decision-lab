# Account deduplication with an audit plan

**For** sales operations and go-to-market engineers cleaning account exports before a CRM import or reassignment.

## The problem it solves

Inbound forms, enrichment tools and reps can create the same account under different legal names. A name-only merge can also collapse separate companies or a subsidiary. This tool proposes merges when both the business domain and normalised name match. It sends similar names across domains, or different names sharing a domain, to review. It does not write to a CRM.

## Try it

The [CSV fixture](../../examples/gtm_dedupe.csv) is illustrative. The `example_note` column in every row marks it as such.

```
$ python -m decisionlab gtm-dedupe examples/gtm_dedupe.csv
Accounts: 6 | auto-merge groups: 1 | review pairs: 2 | distinct: 1 | rejected rows: 0

Auto-merge plan (no CRM changes made)
Keep    Owner     Merge   Domain
------  --------  ------  -------
ac-101  ae-north  ac-204  acme.io

Needs review
Left    Right   Reason
------  ------  -------------------------------------------
ac-101  ac-305  similar names, different or missing domains
ac-410  ac-515  similar names, different or missing domains
```

`ac-101` is older than `ac-204`. Both have `acme.io`, so the plan keeps `ac-101` and its owner, `ae-north`. `getacme.com` could be the same company or a different one, so `ac-305` needs review. The two Northstar rows also need review: one has only a personal email address. `ac-620` has no match and is distinct.

Run `python -m decisionlab gtm-dedupe examples/gtm_dedupe.csv --json` to get a structured audit plan with the kept ID, owner, merged IDs, domains, names, reasons, and rejected row messages. The `records` key carries every accepted, normalised source record, including its original owner, date and personal-email flag. The other keys are `auto_merge`, `needs_review`, `distinct` and `issues`. A nonzero exit code means at least one row was rejected. Fix rejected rows before using a plan downstream.

## Input and method

Supply a UTF-8 CSV or JSONL file. Each record needs text fields `record_id`, `company_name` and `created_at` in `YYYY-MM-DD` form. `owner` is optional in JSONL and may be blank; CSV needs its header. Include `domain` or `email`, or both. A missing business domain leaves the record eligible only for name review. Extra fields are ignored. Duplicate IDs stop the plan. Invalid rows are reported with line numbers, and valid rows stay in the output.

The resolver lowercases domains, removes a URL scheme, path and leading `www`, and keeps other subdomains separate. It ignores common personal email providers as merge keys. It strips trailing legal suffixes including `GmbH`, `UG`, `BV`, `B.V.`, `Ltd`, `Inc` and `Pvt Ltd` from name comparison. Two records form an auto-merge group only when both the business domain and normalised name match. Each group keeps the oldest `created_at` record, with the record ID breaking date ties. It keeps that record's owner, or the oldest nonblank owner when the oldest has no owner. Different names on the same domain go to review. Similar names across different domain groups also become review pairs at a fixed similarity threshold of `0.86`; the score is a queueing heuristic, not proof of identity. The plan is deterministic and has no external service dependency.

## What it does not do

- It does not merge records or change CRM ownership. A human must approve and execute any write-back.
- It does not know whether two domains are aliases, whether a subdomain is a separate account, or whether two legal entities share a website. These need review against source records.
- The personal-email list is limited to common providers. The name threshold can miss aliases and can flag unrelated names.
- It uses calendar dates, not full CRM timestamps, to choose the oldest record. Supply a stable record ID to break same-day ties.
