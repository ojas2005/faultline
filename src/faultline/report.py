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
