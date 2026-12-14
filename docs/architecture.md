# Architecture and tradeoffs

## Why several agents?

The live backend starts one coordinator session that discovers four native Markdown
subagents. The coordinator requests three specialists in parallel, then a skeptic.
The specialist conversations are separate; the skeptic receives canonical validated
analyses through the delegation hook. Role prompts and coordinator instructions
live in `src/faultline/agent_definitions/` and ship with the Python package.

## Trust boundaries

1. Pydantic validates the input schema and timezone-aware timestamps. Reads are
   bounded before JSON parsing; the loader never follows a source field as a path.
2. The coordinator starts in a temporary directory containing only the bundled
   `.claude/agents/*.md` definitions. `setting_sources=["project"]` enables native
   discovery without user settings. Built-in general-purpose agents are disabled.
3. Only the coordinator may use `Agent`; subagents may search/read the evidence and
   submit findings. Pre-tool hooks bind submissions to the running subagent role,
   disallow other tools and recursive/duplicate delegation, and gate the skeptic on
   three completed, validated specialists. Hooks replace delegation prompts with
   canonical inputs so the coordinator cannot rewrite specialist findings.
   `dontAsk` and tool restrictions do not replace operating-system isolation;
   environment variables, credentials, and organization policy remain external.
4. Schema-valid agent output is checked again by the application. Every supporting
   and contrary quote must be an exact substring of its referenced evidence record.
5. All specialists must succeed before the skeptic runs. The report preserves every
   agent's findings and uncertainty, with no model synthesis stage after validation.

## Failure semantics

Malformed inputs, duplicate IDs, invalid quotes, exhausted SDK turns/budget, missing
structured output, and timed-out sessions fail the investigation. A rejected submission or invalid delegation fails the coordinator run; cleanup
depends on the SDK cancelling its child tasks/process. The timeout bounds the entire
live investigation, including subagents. Reports are written only after the full workflow validates, and existing
output paths are refused. The manifest is written last as a completion marker. Failed writes attempt to remove
files created by that call; a process crash or cleanup failure can leave partial artifacts. Exit code 1 indicates failure; Ctrl-C uses 130.

## Cost and observability

The configured budget covers the coordinator and its subagents together. Limits are
SDK estimates, not billing guarantees. `--max-turns` limits the coordinator;
`--timeout` bounds the entire live investigation. Started/validated events go to
stderr. Aggregate cost and coordinator session ID are saved on the investigation;
per-role costs are zero and session IDs unset, avoiding fabricated allocations.
Raw hidden reasoning is neither requested nor saved. There is no resumable run store;
failed sessions may still incur charges.

## Extending the project

Add telemetry exporters outside the agent tool boundary, then normalize their records
into the Bundle schema. Preserve original source references and timestamp offsets.
Add a new analysis role only when it introduces a useful competing mechanism. Update
the coordinator prompt and hook role gates when changing the workflow. For production use,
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
