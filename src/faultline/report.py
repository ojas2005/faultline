import json
from pathlib import Path

from .evidence import fingerprint
from .integrity import build_manifest
from .models import AgentResult, Bundle, Finding, Investigation


def inline(text: str) -> str:
    text = " ".join(text.split())
    for character in ("\\", "`", "*", "_", "[", "]", "<", ">", "#", "|"):
        text = text.replace(character, "\\" + character)
    return text


def timeline_lines(bundle: Bundle) -> list[str]:
    lines = ["## Timeline", ""]
    for e in sorted(bundle.evidence, key=lambda item: item.timestamp):
        lines.append(
            f"- {e.timestamp.isoformat()} · {inline(e.service)} · [{e.id}](#{e.id.lower()})"
        )
    return lines


def finding_lines(finding: Finding) -> list[str]:
    lines = [
        f"### {inline(finding.claim)}",
        "",
        f"Confidence: **{finding.confidence}** (uncalibrated)",
        "",
    ]
    for label, citations in [
        ("Supports", finding.supporting),
        ("Contradicts / qualifies", finding.contradicting),
    ]:
        for citation in citations:
            lines.append(
                f"- {label}: [{citation.evidence_id}](#{citation.evidence_id.lower()})"
                f" — {inline(citation.quote)}"
            )
    return lines + ["", f"Next check: {inline(finding.next_check)}", ""]


def agent_lines(result: AgentResult) -> list[str]:
    lines = [f"## {inline(result.role.title())}", ""]
    for finding in result.analysis.findings:
        lines += finding_lines(finding)
    if result.analysis.unknowns:
        lines += ["Unknowns:", ""] + [f"- {inline(u)}" for u in result.analysis.unknowns]
    return lines


def ledger_lines(bundle: Bundle) -> list[str]:
    lines = ["## Evidence ledger", ""]
    for e in bundle.evidence:
        lines += [f"### {e.id}", "", f"Source: {inline(e.source)}", "", f"> {inline(e.text)}", ""]
    return lines


def markdown(run: Investigation, bundle: Bundle) -> str:
    total_cost = run.coordinator_cost_usd + sum(r.cost_usd for r in run.results)
    lines = [
        f"# {inline(run.title)}",
        "",
        f"Mode: **{run.mode}**",
        "",
        "> Decision support: hypotheses require human review. No changes were executed.",
        "",
        f"Evidence fingerprint: `{run.bundle_sha256}`",
        "",
        f"Reported SDK cost: ${total_cost:.4f}",
        "",
    ]
    lines += timeline_lines(bundle)
    for result in run.results:
        lines += [""] + agent_lines(result)
    lines += [""] + ledger_lines(bundle)
    return "\n".join(lines)


def artifact_payloads(run: Investigation, bundle: Bundle) -> dict[str, bytes]:
    if run.bundle_sha256 != fingerprint(bundle):
        raise ValueError("run and evidence fingerprint do not match")
    return {
        "report.md": markdown(run, bundle).encode("utf-8"),
        "investigation.json": (run.model_dump_json(indent=2) + "\n").encode("utf-8"),
        "evidence.json": (bundle.model_dump_json(indent=2) + "\n").encode("utf-8"),
    }


def write_artifacts(parent: Path, run: Investigation, bundle: Bundle) -> Path:
    payloads = artifact_payloads(run, bundle)
    manifest = json.dumps(build_manifest(payloads, run), indent=2).encode("utf-8") + b"\n"
    parent.mkdir(parents=True, exist_ok=False)
    created = []
    try:
        # Manifest is the completion marker and is written last.
        for name, data in [*payloads.items(), ("manifest.json", manifest)]:
            path = parent / name
            with path.open("xb") as stream:
                created.append(path)
                stream.write(data)
    except BaseException:
        for path in reversed(created):
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pass
        try:
            parent.rmdir()
        except OSError:
            pass
        raise
    return parent
