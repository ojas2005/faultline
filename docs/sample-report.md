# Checkout outage: shared database connection exhaustion

Mode: **demo**

> Decision support: hypotheses require human review. No changes were executed.

Evidence fingerprint: `e488333cb346eb62dd47d98857dd5e4adffdc9f0dbb8f2b8bd6042b022fe2966`

Reported SDK cost: $0.0000

## Timeline

- 2026-11-17T09:50:23+00:00 · postgres · [E011](#e011)
- 2026-11-17T09:55:31+00:00 · postgres · [E007](#e007)
- 2026-11-17T09:58:12+00:00 · checkout · [E001](#e001)
- 2026-11-17T10:01:08+00:00 · payments · [E009](#e009)
- 2026-11-17T10:02:37+00:00 · checkout · [E002](#e002)
- 2026-11-17T10:04:19+00:00 · postgres · [E003](#e003)
- 2026-11-17T10:04:28+00:00 · checkout · [E004](#e004)
- 2026-11-17T10:05:16+00:00 · inventory · [E008](#e008)
- 2026-11-17T10:05:43+00:00 · checkout · [E005](#e005)
- 2026-11-17T10:06:14+00:00 · payments · [E006](#e006)
- 2026-11-17T10:07:39+00:00 · postgres · [E012](#e012)
- 2026-11-17T10:11:52+00:00 · checkout · [E010](#e010)

## Telemetry

### Database connection exhaustion precedes elevated checkout errors and also affects inventory.

Confidence: **high** (uncalibrated)

- Supports: [E003](#e003) — postgres active\_connections=498 max\_connections=500 cpu=38%
- Supports: [E004](#e004) — checkout database connection refused: remaining connection slots are reserved
- Supports: [E005](#e005) — checkout error\_rate=31% p99\_ms=9200 request\_rate=425/s
- Supports: [E008](#e008) — inventory database connection refused: remaining connection slots are reserved

Next check: Compare connection ownership and per-service connection counts around 10:02–10:05 UTC.

Unknowns:

- The bundle does not establish the first failing request or total affected users.

## Changes

### The checkout pool increase is a plausible trigger, but configured capacity is not actual connection usage.

Confidence: **medium** (uncalibrated)

- Supports: [E002](#e002) — checkout v2.8 rolled out; DB\_POOL\_MAX changed from 10 to 80; replicas=12
- Supports: [E003](#e003) — postgres active\_connections=498 max\_connections=500 cpu=38%
- Supports: [E011](#e011) — Connection capacity planning must account for per-replica pools and other database clients.

Next check: Inspect actual checkout connection counts; 12 × 80 = 960 configured slots exceeds the shared limit of 500.

Unknowns:

- No connection attribution or controlled rollback outcome is available.

## Dependencies

### The shared database explains inventory impact; a payment-provider outage is less consistent with the evidence.

Confidence: **medium** (uncalibrated)

- Supports: [E007](#e007) — checkout and inventory share postgres; inventory uses a separate application pool
- Supports: [E008](#e008) — inventory database connection refused: remaining connection slots are reserved
- Contradicts / qualifies: [E006](#e006) — payments provider success\_rate=99.98% p99\_ms=240; within baseline
- Contradicts / qualifies: [E012](#e012) — postgres lock\_waiters=0 disk\_latency\_ms=2 replication\_lag\_ms=18; within baseline

Next check: Inspect all PostgreSQL client pools and verify whether connection slots, rather than CPU or locks, constrained requests.

Unknowns:

- Other database clients may contribute to saturation.

## Skeptic

### Pool expansion remains a hypothesis: no completed rollback or per-client attribution proves causality.

Confidence: **medium** (uncalibrated)

- Supports: [E002](#e002) — checkout v2.8 rolled out; DB\_POOL\_MAX changed from 10 to 80; replicas=12
- Supports: [E003](#e003) — postgres active\_connections=498 max\_connections=500 cpu=38%
- Supports: [E010](#e010) — checkout rollback initiated; completion status not recorded in this bundle
- Contradicts / qualifies: [E009](#e009) — payments v4.1 deployed: updated receipt text only; no database configuration changes

Next check: Obtain rollback completion and post-rollback error/connection metrics; compare with a per-client connection breakdown.

Unknowns:

- A concurrent connection leak or another client cannot yet be excluded.
- A rollback request is not evidence of recovery.

## Evidence ledger

### E001

Source: prometheus/export

> checkout error\_rate=0.2% p99\_ms=180 request\_rate=420/s

### E002

Source: deploy/events

> checkout v2.8 rolled out; DB\_POOL\_MAX changed from 10 to 80; replicas=12

### E003

Source: prometheus/export

> postgres active\_connections=498 max\_connections=500 cpu=38%

### E004

Source: checkout/application

> checkout database connection refused: remaining connection slots are reserved

### E005

Source: prometheus/export

> checkout error\_rate=31% p99\_ms=9200 request\_rate=425/s

### E006

Source: prometheus/export

> payments provider success\_rate=99.98% p99\_ms=240; within baseline

### E007

Source: service-catalog

> checkout and inventory share postgres; inventory uses a separate application pool

### E008

Source: inventory/application

> inventory database connection refused: remaining connection slots are reserved

### E009

Source: deploy/events

> payments v4.1 deployed: updated receipt text only; no database configuration changes

### E010

Source: deploy/events

> checkout rollback initiated; completion status not recorded in this bundle

### E011

Source: runbooks/pool-sizing

> Connection capacity planning must account for per-replica pools and other database clients.

### E012

Source: prometheus/export

> postgres lock\_waiters=0 disk\_latency\_ms=2 replication\_lag\_ms=18; within baseline
