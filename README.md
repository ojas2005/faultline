# Faultline

**Investigate the outage. Challenge the explanation. Keep the evidence.**

Faultline is a Python multi-agent incident investigation project built with the
[Claude Agent SDK](https://github.com/anthropics/claude-agent-sdk-python). It turns a
bounded export of logs, metrics, deployment events, and dependency records into a
reviewable incident dossier with exact source quotations and explicit unknowns.

An outage often comes with an obvious suspect: the last deployment. Faultline asks
three independent investigators to examine different failure mechanisms, then gives
their findings to a skeptic. A deterministic verifier rejects fabricated quotations
before any successful dossier is written. Agreement does not establish causality.

## Try the incident without an API key

Requires Python 3.11+ and [uv](https://docs.astral.sh/uv/getting-started/installation/).
Run these commands from the repository root:

```sh
uv sync --extra dev --locked
uv run faultline examples/checkout-outage/bundle.json \
  --demo-responses examples/checkout-outage/demo-responses.json \
  --out runs/checkout-demo
cat runs/checkout-demo/report.md
```

The demo replays **handwritten synthetic agent responses** through the same schema,
citation verifier, orchestration, and report pipeline. It makes no model calls and
must not be interpreted as a benchmark of Claude. Use a new output path on each run.
See the [sample dossier](docs/sample-report.md) without installing anything.

## The incident

Twelve checkout replicas receive a configuration change increasing each database
pool from 10 to 80. PostgreSQL approaches its 500-connection limit; checkout and
inventory begin refusing connections. A payments deploy happens nearby in time,
but provider telemetry stays healthy. A rollback is initiated, with no completion
or recovery observations in the bundle.

The useful conclusion is a testable hypothesis, not a confident story: pool expansion
could explain the shared failure, but connection ownership and post-rollback metrics
are needed to distinguish it from a leak or another client exhausting capacity.

## Run real Claude agents

Follow Anthropic's [SDK authentication setup](https://code.claude.com/docs/en/agent-sdk/quickstart).
For direct API billing, set your own key in the shell:

```sh
export ANTHROPIC_API_KEY='your-key'
uv run faultline examples/checkout-outage/bundle.json \
  --out runs/live-investigation --budget 2 --timeout 180 --max-turns 12
```

Optionally set `--model` to a model ID available to your account. Otherwise the SDK
chooses its default. The SDK launches the Claude Code runtime. Installation and live
runs require network access. This project does not include credentials.

The requested budget applies to the entire coordinator session, including its
subagents. SDK cost limits are approximate and may be exceeded by an in-flight
request. `--timeout` now bounds the whole live investigation, rather than each
agent separately. `--max-turns` limits the coordinator's turns. API authentication
and billing are managed by the SDK.

## How the agents collaborate

```mermaid
flowchart LR
    B[Validated evidence bundle] --> T[Telemetry investigator]
    B --> C[Change investigator]
    B --> D[Dependency investigator]
    T --> V[Schema and exact-quote verification]
    C --> V
    D --> V
    V --> S[Skeptic: counterevidence and missing checks]
    S --> Q[Verify skeptic citations]
    Q --> R[Markdown dossier + JSON artifacts]
```

| Agent | Responsibility | What it challenges |
| --- | --- | --- |
| Telemetry | Failure timing and affected services | Unsupported impact claims |
| Changes | Deployments and configuration deltas | Assuming the latest deploy caused everything |
| Dependencies | Shared bottlenecks and propagation | Ignoring secondary service failures |
| Skeptic | Counterevidence and discriminating checks | Consensus, missing measurements, premature recovery claims |

The live backend uses one Claude coordinator session with native Markdown
subagents. Edit the five files in `src/faultline/agent_definitions/`: the coordinator
instructions and the telemetry, changes, dependencies, and skeptic definitions.
At startup, the app stages the four subagent files into an isolated workspace's
`.claude/agents/` directory and enables only project settings for native discovery.
The coordinator instructions are loaded as the main session's system prompt.
No LangGraph or programmatic `AgentDefinition` objects are involved.

The coordinator requests all three specialists concurrently, waits for their
completion, then invokes the skeptic. Python hooks reject recursive/duplicate
launches, submissions before all specialists have started, and an early skeptic.
Hooks supply the original question/index to every subagent and supply the skeptic
with the three canonical validated analyses. Specialists do not receive one
another's findings. Each agent uses the read-only evidence `search` and `read`
tools, plus `submit` to validate and record its analysis in Python. Invalid schema
or citations fail the investigation; coordinator prose never becomes report input.
Only the coordinator can delegate; shell, file editing, and web tools are unavailable.

The SDK reports aggregate session cost and the coordinator session ID, saved as
`coordinator_cost_usd` and `coordinator_session_id` in `investigation.json`.
Per-role costs remain zero and session IDs unset because this flow does not obtain
individual billing/session metadata. The report counts the aggregate cost once.
Demo mode continues its local replay pipeline without launching Claude.

The application builds the final dossier directly from verified findings. There is
no extra summarizer that can introduce uncited conclusions. The skeptic's disagreement
is preserved alongside the specialist findings, not silently merged into a verdict.

## Inspect and narrow evidence locally

Inspect record counts, time coverage, missing evidence kinds, and common credential
patterns without starting an agent or making model calls:

```sh
uv run faultline examples/checkout-outage/bundle.json --inspect
uv run faultline examples/checkout-outage/bundle.json --inspect \
  --service checkout --kind deployment \
  --since 2026-11-17T10:00:00Z --until 2026-11-17T10:12:00Z
```

Repeat `--service` and `--kind` to select several values. Different filters are
combined with AND; values within the same filter are combined with OR. Time boundaries
are inclusive and require a timezone. Empty selections fail. Filters also apply to
live investigations; use care when excluding another service's counterevidence.
Demo responses reference the full example bundle and may correctly fail citation
validation when their required evidence is filtered out.

Inspection reports potential secret categories and record IDs, never matched values.
It also checks title, question, source, and service fields. Detection is heuristic,
not exhaustive redaction; no evidence is automatically modified. The inspected title
is still user-supplied, so avoid embedding credentials there.

## Bring your own evidence

Start with [bundle.json](examples/checkout-outage/bundle.json). Each record contains:

```json
{
  "id": "E001",
  "timestamp": "2026-11-17T09:58:12Z",
  "kind": "metric",
  "service": "checkout",
  "source": "prometheus/export",
  "text": "checkout error_rate=0.2% p99_ms=180 request_rate=420/s"
}
```

Wrap records in an object with `title`, `question`, and `evidence`. Supported kinds
are `log`, `metric`, `deployment`, `topology`, and `runbook`. IDs must be unique
E-prefixed numbers with 3–6 digits. Timestamps must include a timezone. Inputs are
limited to 128 KB, 200 records, and 4,000 characters per record. Unknown fields are
rejected. Export a narrow incident window with comparable baselines and contrary
observations; avoid feeding only evidence that supports your favorite explanation.

Remove secrets and personal data before a live run: selected evidence is sent to
Anthropic. This sample does not redact or collect data from production systems.

## Artifacts and provenance

| File | Contents |
| --- | --- |
| `report.md` | Timeline, per-agent hypotheses, supporting and contrary quotes, next checks, evidence ledger |
| `investigation.json` | Typed findings, SDK session IDs, reported cost, elapsed time, mode |
| `evidence.json` | Validated input snapshot |
| `manifest.json` | SHA-256 hashes for every payload, normalized bundle digest, run mode, format version |

The fingerprint hashes Pydantic's normalized JSON, not the original input bytes.
Output directories must be new. Agent failure exits nonzero before report creation;
failed writes trigger best-effort cleanup, with the manifest written last as the
completion marker. A process crash can still leave partial artifacts. Output snapshots
contain the supplied evidence and should be handled with the same access controls.

Verify a saved dossier without contacting Claude:

```sh
uv run faultline-verify runs/checkout-demo
```

Verification checks all payload hashes, normalized input provenance, mode/title
consistency, all four agent results in order, and exact citations. It rejects missing,
oversized, and symlinked payloads. Hashes detect accidental edits; they are not signatures
and do not protect against someone replacing an entire dossier and its hashes.

## Development

```sh
uv sync --extra dev --locked
uv run pytest -q
uv run ruff check .
uv run ruff format --check .
```

Tests cover schema boundaries, exact-quote rejection, provenance changes, dependency
ordering, cancellation, artifact reuse, SDK options, empty responses, budget errors,
timeout handling, selection boundaries, local inspection, MCP handlers, artifact
corruption, and failed-write cleanup. SDK tests stub the message stream; they are not live model tests.
GitHub Actions runs these checks on Python 3.11 and 3.12 without an API key.
For slow connections, if Claude Code is already installed, use
`uv sync --extra dev --locked --no-binary-package claude-agent-sdk` to build the
official SDK source package without downloading its bundled runtime.

See [architecture and tradeoffs](docs/architecture.md) for operational limitations.

## Scope and limitations

This is a usable reference project, not an autonomous SRE. It does not apply fixes,
connect to production, discover evidence outside the bundle, or prove root cause.
Exact quotes prove that a source contains text; they do not prove the text is true,
complete, or logically supports a claim. Confidence labels are uncalibrated.
A skeptic can share the other agents' biases. Prompt injection defenses reduce
exposure but are not a security boundary for hostile runtime configuration.

## Repository history

Reworked into **90 focused commits** covering individual functions, schemas, regression
cases, and documentation. See the [commit map](docs/commit-map.md). The original
eight commits remain on `archive/initial-eight-commits`. Author and committer dates were deliberately
assigned across December 8–14, 2026, with varied times, for this sample's requested
history. Those dates do not represent actual elapsed development time.

## License

[MIT](LICENSE).
