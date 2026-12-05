# PR reconciliation execution evidence

Source and environment, exact commands/exits, per-suite counts and cached task
disclosure are in `local-results.json`. Exact captured stdout+stderr strings and
their original digests are in `*.raw.json`; readable `*.txt` views remove only
trailing console whitespace. All required local command exits are zero. Counts are
192 passed, zero failed, one existing Windows-skipped Linux platform test, plus
the separate successful npm package smoke checks. A skip is NOT_PROVEN.

`pr-review-records.json` records every reviewed PR head, fresh hosted check URL
and merge result or preserved integration ancestry. This package predates the
combined hosted PR/main run; their immutable run URLs and results are recorded
by GitHub. They must pass before code integration is complete.

Independent review is source-only and scoped; see `INDEPENDENT-REVIEW.md`.
No development runner, namespace run, signed receipt, test pass or audit result
is represented as real Firecracker/KVM proof or complete security certification.
Pilot release gates remain incomplete as recorded in the delivery status.
