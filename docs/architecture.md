# Architecture and tradeoffs

## Why several agents?

Independent specialist contexts reduce early anchoring on a single explanation.
The skeptic receives all verified findings and can use the same evidence tools to
challenge them. This separation costs four model sessions and does not guarantee
independence in the statistical sense. The workflow is deliberately fixed: no
recursive delegation, unbounded planning loop, or autonomous remediation.

## Trust boundaries

1. Pydantic validates the input schema and timezone-aware timestamps. Reads are
   bounded before JSON parsing; the loader never follows a source field as a path.
2. Each Claude session starts in an empty temporary working directory with no
   project/user setting sources and no built-in tools. An in-process MCP server
   supplies only evidence search and lookup; no outbound integrations are configured.
3. Agents treat evidence and prior findings as untrusted data. Tool permissions use
   `dontAsk`; only the two evidence tools are pre-approved. This does not replace
   operating-system isolation. Use a dedicated container for untrusted deployments;
   runtime environment variables, credentials, and organization policy remain external.
4. Schema-valid agent output is checked again by the application. Every supporting
   and contrary quote must be an exact substring of its referenced evidence record.
5. All specialists must succeed before the skeptic runs. The report preserves every
   agent's findings and uncertainty, with no model synthesis stage after validation.

## Failure semantics

Malformed inputs, duplicate IDs, invalid quotes, exhausted SDK turns/budget, missing
structured output, and timed-out sessions fail the investigation. Concurrent specialist
failure cancels siblings. Cancellation still depends on the SDK cleaning up its child
process. Reports are written only after the full workflow validates, and existing
output paths are refused. The manifest is written last as a completion marker. Failed writes attempt to remove
files created by that call; a process crash or cleanup failure can leave partial artifacts. Exit code 1 indicates failure; Ctrl-C uses 130.

## Cost and observability

The total configured budget is split into four per-session limits. Limits are SDK
estimates, not billing guarantees. Started/validated events go to stderr; artifacts
include session IDs, reported USD cost, elapsed time, and a normalized input digest.
Raw hidden reasoning is neither requested nor saved. There is no resumable run
store; failed sessions may still incur charges. Avoid rerunning until the cause of
failure is understood.

## Extending the project

Add telemetry exporters outside the agent tool boundary, then normalize their records
into the Bundle schema. Preserve original source references and timestamp offsets.
Add a new analysis role only when it introduces a useful competing mechanism. Update
the budget allocation if changing the four-session workflow. For production use,
add redaction, identity-scoped storage, retention policies, live-model evaluation on
labeled incidents, and stronger process isolation before connecting sensitive data.


## Local preparation and artifact verification

Selection is deterministic and occurs before the agent backend is constructed.
Service/kind sets are intersected with an inclusive, timezone-aware time window;
empty selections fail. Inspection operates on that selected bundle without starting
Claude. It reports potential credential categories and record IDs without matched
values. These heuristics do not establish that evidence is safe to send.

Payload hashes cover the report, typed investigation, and normalized evidence bytes.
The standalone verifier also checks the manifest version, required file set, normalized
bundle digest, mode/title agreement, ordered agent roles, and all quoted citations.
It refuses symlinked payloads and bounds reads. This is a local consistency check,
not authenticated provenance; external signing and access control remain deployment
concerns. A report's exact bytes are hashed, but its prose is not a proof of causality.
