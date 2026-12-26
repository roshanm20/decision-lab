---
title: Activation should count workspaces that reach their own data
date: 2026-12-26
track: metric
summary: For an illustrative B2B analytics product, I would count matured new workspaces that run a successful query on customer data, then check whether those workspaces return.
sources: 4
---

## The decision

I would call a workspace activated when one of its customer members completes a successful query against that workspace's customer data within **336 hours of creation**. This is a proposed definition for an illustrative B2B analytics product, not a measured benchmark or a claim about a real product. The window is a choice to test with actual onboarding timelines. I would count workspaces, rather than users, because several members can use one workspace and the product decision here concerns the account. [Amplitude's account-level reporting guide](https://amplitude.com/docs/analytics/account-level-reporting) explains the difference between analysing accounts and individuals (checked 2026-12-26).

The event is a proxy for first value: the product returned a result from the customer's own data. It is stronger than counting a page view or connection click, but a successful query can still be trivial. [Amplitude's activation-event guide](https://amplitude.com/docs/data/data-assistant-user-solutions/activation-event-audit) says the event should represent a value outcome and that a candidate needs validation against subsequent behaviour (checked 2026-12-26). I would compare this candidate with later repeat analysis before treating it as the team's north star input.

## Formula and boundaries

**Denominator:** every non-internal, non-test workspace created in the selected creation cohort whose full 336-hour window has elapsed by the reporting cut-off. Keep workspaces that later churn or are deleted in the creation ledger, or the denominator will improve just because failures disappeared.

**Numerator:** denominator workspaces with at least one successful query on customer data by a customer actor in the half-open interval `[created_at, created_at + 336 hours)`. Repeated queries count once. A query exactly at 336 hours is outside the window. The rate is numerator divided by denominator; report `NULL` if there are no eligible workspaces. The 336 hours is 14 elapsed 24-hour days, regardless of local daylight-saving changes.

I would compare cohorts by creation date, not mix newly created workspaces with those that already had time to activate. [Mixpanel's cohort documentation](https://docs.mixpanel.com/docs/users/cohorts) describes grouping users by shared properties or behaviour for comparison (checked 2026-12-26). Here I apply the same idea to workspaces; the chosen 336-hour maturity rule is my own.

## SQL for the proposed event schema

This PostgreSQL query assumes an append-only `workspaces` creation ledger with a unique `id`, `created_at` as `timestamptz`, and boolean `is_internal` and `is_test` flags. It assumes `query_runs` has `workspace_id`, `occurred_at` as the completion time in `timestamptz`, `status`, `data_source_kind` and `actor_kind`. The value `actor_kind = 'customer'` means a member of that workspace. Those table and column names are illustrative. Bind the three parameters as cohort start, cohort end and reporting cut-off, all in UTC. The [PostgreSQL expression documentation](https://www.postgresql.org/docs/current/sql-expressions.html) defines the `FILTER` aggregate used below (checked 2026-12-26).

```sql
PREPARE workspace_activation (timestamptz, timestamptz, timestamptz) AS
WITH cohort AS (
    SELECT w.id, w.created_at
    FROM workspaces AS w
    WHERE w.created_at >= $1
      AND w.created_at < $2
      AND w.created_at <= $3 - INTERVAL '336 hours'
      AND w.is_internal IS FALSE
      AND w.is_test IS FALSE
), marked AS (
    SELECT w.id,
           EXISTS (
               SELECT 1
               FROM query_runs AS q
               WHERE q.workspace_id = w.id
                 AND q.status = 'succeeded'
                 AND q.data_source_kind = 'customer'
                 AND q.actor_kind = 'customer'
                 AND q.occurred_at >= w.created_at
                 AND q.occurred_at < w.created_at + INTERVAL '336 hours'
           ) AS activated
    FROM cohort AS w
)
SELECT COUNT(*) AS eligible_workspaces,
       COUNT(*) FILTER (WHERE activated) AS activated_workspaces,
       COUNT(*) FILTER (WHERE activated)::numeric / NULLIF(COUNT(*), 0) AS activation_rate
FROM marked;
```

## What could break or game it

- **Event quality:** retries or duplicate query events do not inflate the numerator because `EXISTS` checks a workspace once. A missing success event still makes a genuinely activated workspace look inactive. Reconcile query events with server logs and alert on missing workspace IDs.
- **Eligibility flags:** this query excludes rows where either internal or test flag is null. Count and investigate those unknown rows separately so changing flag completeness does not quietly move the rate.
- **Clock and account history:** use server timestamps in UTC and a stable workspace ID. Do not join to a current-only workspace table that has lost closed accounts. Reject a success event stamped before the workspace existed.
- **Late events:** the cut-off uses the event's completion time, not its ingestion time. A late-arriving query run can revise a past cohort rate. Keep a separate data-freshness check and mark reports as provisional until event delivery is complete.
- **Gaming:** a team could run a harmless query for each new workspace to lift the rate. Pair it with later repeat use of customer data and review a sample of query outcomes. A more demanding candidate, such as a report viewed by another team member, could better represent value if the product supports it.

## What would change my mind

I would replace the query event if follow-up data showed that workspaces meeting it did not return to analyse customer data more often than otherwise similar workspaces. I would also change the 336-hour window if the observed time-to-first-use distribution showed that normal implementations routinely need longer. An association with retention would support this proxy but would not prove the query caused retention; [Amplitude's event audit](https://amplitude.com/docs/data/data-assistant-user-solutions/activation-event-audit) makes that distinction.

## Sources

- [Amplitude, activation event audit](https://amplitude.com/docs/data/data-assistant-user-solutions/activation-event-audit), checked 2026-12-26.
- [Amplitude, account-level reporting](https://amplitude.com/docs/analytics/account-level-reporting), checked 2026-12-26.
- [Mixpanel, cohorts](https://docs.mixpanel.com/docs/users/cohorts), checked 2026-12-26.
- [PostgreSQL, value expressions and aggregate filters](https://www.postgresql.org/docs/current/sql-expressions.html), checked 2026-12-26.
