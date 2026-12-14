import json
from pathlib import Path

from .models import Bundle, Investigation


def inline(text: str) -> str:
    return text.replace("\n", " ").replace("\r", " ").replace("`", "'")


def markdown(run: Investigation, bundle: Bundle) -> str:
    lines = [
        f"# {inline(run.title)}",
        "",
        f"Mode: **{run.mode}**",
        "",
        "> Decision support: hypotheses require human review. No changes were executed.",
        "",
        f"Evidence fingerprint: `{run.bundle_sha256}`",
        "",
        f"Reported SDK cost: ${sum(r.cost_usd for r in run.results):.4f}",
        "",
        "## Timeline",
        "",
    ]
    for e in sorted(bundle.evidence, key=lambda item: item.timestamp):
        lines.append(
            f"- {e.timestamp.isoformat()} · {inline(e.service)} · [{e.id}](#{e.id.lower()})"
        )
    for result in run.results:
        lines += ["", f"## {result.role.title()}", ""]
        for finding in result.analysis.findings:
            lines += [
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
                        f"- {label}: [{citation.evidence_id}]"
                        f"(#{citation.evidence_id.lower()}) — {inline(citation.quote)}"
                    )
            lines += ["", f"Next check: {inline(finding.next_check)}", ""]
        if result.analysis.unknowns:
            lines += ["Unknowns:", ""] + [f"- {inline(u)}" for u in result.analysis.unknowns]
    lines += ["", "## Evidence ledger", ""]
    for e in bundle.evidence:
        lines += [f"### {e.id}", "", f"Source: {inline(e.source)}", "", f"> {inline(e.text)}", ""]
    return "\n".join(lines)


def write_artifacts(parent: Path, run: Investigation, bundle: Bundle) -> Path:
    # Refuse reuse: a failed run can never be mistaken for a previous successful report.
    parent.mkdir(parents=True, exist_ok=False)
    (parent / "report.md").write_text(markdown(run, bundle))
    (parent / "investigation.json").write_text(run.model_dump_json(indent=2) + "\n")
    (parent / "evidence.json").write_text(bundle.model_dump_json(indent=2) + "\n")
    (parent / "manifest.json").write_text(
        json.dumps(
            {
                "bundle_sha256": run.bundle_sha256,
                "mode": run.mode,
                "notice": "Quotes are verified; causal claims require human review.",
            },
            indent=2,
        )
        + "\n"
    )
    return parent
