# UTM tag audit

**For** marketers who need campaign reports to group the same labels together.

## The problem it solves

Campaign links can spell a source or campaign several ways. Analytics treats parameter values as case sensitive, so `LinkedIn` and `linkedin` can appear as separate report rows. This audit shows a proposed clean mapping and flags missing tags and likely typos for review.

## Run it

The [CSV fixture](../../examples/utm_audit.csv) is illustrative. Every row says `example_data=illustrative`.

```
$ python -m decisionlab utm-audit examples/utm_audit.csv
URLs: 3 | Flagged: 3 | Rejected rows: 0
Line  Clean source  Clean medium  Clean campaign  Findings
----  ------------  ------------  --------------  -----------------------------------------------------------------------------------------------------
   2  linkedin      paid-social   spring-launch   normalise utm_source; normalise utm_medium; normalise utm_campaign; review campaign near spring-lauch
   3  linkedin      paid-social   spring-lauch    review campaign near spring-launch
   4  linkedin      (missing)     spring-launch   missing utm_medium
```

Line 2 maps `LinkedIn` to `linkedin` and `Paid_Social` to `paid-social`. Lines 2 and 3 have similar campaign names under the same source and medium; inspect the original campaign plan before treating them as one. Line 4 has no medium. [Google Analytics documents](https://support.google.com/analytics/answer/10917952?hl=en-uk) case-sensitive UTM values and recommends source, medium and campaign tags to avoid missing report values.

## Input and method

Supply a UTF-8 CSV with a `url` column containing absolute HTTP or HTTPS links. Other columns are ignored. The tool reads `utm_source`, `utm_medium` and `utm_campaign`. It trims and lowercases their values, then replaces spaces, underscores and repeated hyphens with one hyphen. This cleaned mapping is a suggestion, not a rewrite of the URL. A missing or blank tag is flagged. A repeated tag in one URL is rejected with its line number because the intended value is ambiguous. Invalid rows are reported and the command exits with code 1 when any are rejected.

For a likely campaign typo, it compares cleaned campaign names only when nonblank cleaned source and medium match. Similarity of at least 0.8 in either comparison direction in Python's sequence matching algorithm creates a review flag on both rows. It does not automatically combine campaigns.

## What it does not do

- It does not open links, check redirects or change live campaign tags.
- It does not know your approved naming scheme. Review every proposed mapping before changing reports or links.
- Similarity can miss aliases and flag genuinely different campaign names. The flag asks for review, not a merge.
- It checks three common UTM fields only. It does not validate `utm_id`, `utm_content`, `utm_term` or platform-specific tracking parameters.
