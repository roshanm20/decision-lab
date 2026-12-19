# Sales handoff queue from webhook events

**For** go-to-market teams that need to see which accounts are waiting for an account executive (AE) to accept a handoff from a business development representative.

## The problem it solves

A qualified account needs a named owner and a time limit for follow-up. Repeated deliveries can inflate the waiting list. An acceptance that arrives ahead of its qualification can disappear if the receiver only updates existing rows. This tool stores deliveries in SQLite and derives the queue from when the events happened. [Stripe's webhook delivery guide](https://docs.stripe.com/webhooks#event-ordering) documents why integrations need to account for delivery order and retries.

## Try the replay

The [JSON Lines fixture](../../examples/gtm_handoff.jsonl) contains illustrative accounts and events. The replay below runs in memory.

```
$ python -m decisionlab gtm-handoff replay examples/gtm_handoff.jsonl --as-of 2026-12-19T12:00:00Z
Replay | stored: 5 | duplicates: 1 | rejected: 0
Queue at 2026-12-19T12:00:00+00:00 | open: 2 | overdue: 1 (target: 24 h)
Handoff  Account  Owner     Hours  Status
-------  -------  --------  -----  -------
h-101    ac-01    ae-north   52.0  OVERDUE
h-102    ac-02    ae-west     4.0  WAITING
```

`h-101` is 52 hours old and appears once even though the event was delivered twice with equivalent time offsets. `h-102` is still waiting at noon, because its acceptance happened later. `h-103` is already closed. Its acceptance reached the receiver first, and its qualification happened first.

## Receive a local webhook

Start the receiver in one terminal.

```bash
python -m decisionlab gtm-handoff serve --db handoffs.sqlite3
```

In another terminal, send the same synthetic event twice to see the stored and duplicate responses.

```bash
curl -H 'Content-Type: application/json' -d '{"event_id":"ev-demo","handoff_id":"h-demo","type":"qualified","occurred_at":"2026-12-18T09:00:00Z","account_id":"ac-01","owner_id":"ae-north"}' http://127.0.0.1:8765/events
```

Use this POST command in PowerShell.

```powershell
$event = '{"event_id":"ev-demo","handoff_id":"h-demo","type":"qualified","occurred_at":"2026-12-18T09:00:00Z","account_id":"ac-01","owner_id":"ae-north"}'
Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:8765/events' -ContentType 'application/json' -Body $event
```

Read the resulting SQLite queue.

```bash
python -m decisionlab gtm-handoff queue --db handoffs.sqlite3 --as-of 2026-12-19T12:00:00Z
```

An event needs `event_id`, `handoff_id`, `type` and an `occurred_at` timestamp such as `2026-12-18T09:00:00Z`. Use seconds, optionally up to six fractional digits, and either `Z` or an offset such as `+05:30`. A `qualified` event also needs `account_id` and `owner_id`. Use letters or digits at the start of each ID, with up to 128 characters from letters, digits, `.`, `_`, `:` and `-`. Additional payload fields are ignored. Give each new qualification cycle its own handoff ID.

| Response | Meaning |
| --- | --- |
| `201` | Stored a new event and committed it to SQLite. |
| `200` | This event ID and its stored fields already match. |
| `409` | The event ID exists with different stored fields. Investigate the producer before replaying. |
| `400` or `413` | Invalid event or request body over 64 KiB. |
| `503` | SQLite could not finish the write. The response gives a short retry delay. |

To keep a file outside the server, add `--db handoffs.sqlite3` to `replay`. It reports malformed and conflicting lines, keeps valid events, and exits with code `1` when any lines are rejected. With a file-backed store, a corrected batch can be replayed against the same database.

## The method

SQLite holds one row per event ID. Inserts use bound parameters and run in a transaction. A conflicting reuse of an ID never replaces the first stored event. A window query takes the first qualification per handoff, using the event ID to break time ties. An acceptance for that handoff clears it when its event time is at or after qualification and by the report time. The queue sorts open handoffs by qualification time, oldest first, and flags them when the unrounded elapsed time reaches `--sla-hours`.

The first production measurement I would take is the number of overdue handoffs by owner, backed by the individual records people can act on. For a live integration, I would also monitor rejected deliveries and the lag between occurrence and receipt. Those expose different problems in the workflow.

## What it does not do

- The receiver is a loopback-only demo with synthetic events. A public CRM receiver needs its provider's authenticated delivery format, durable operations and monitoring before deployment.
- The example uses pre-assigned account and owner IDs. Identity matching, routing rules, reassignment and CRM write-back belong to the upstream process.
- `--as-of` filters stored events by occurrence time. A late delivery can change the result of a past report. The store models an open queue and leaves conversion reports and alerts to downstream consumers.
