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
