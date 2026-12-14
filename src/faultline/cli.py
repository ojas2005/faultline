import argparse
import asyncio
import sys
from pathlib import Path

from .agents import ClaudeBackend, Limits
from .demo import DemoBackend
from .evidence import load_bundle
from .pipeline import investigate
from .report import write_artifacts


def parser():
    cli = argparse.ArgumentParser(description="Evidence-first, multi-agent incident investigation")
    cli.add_argument("bundle", type=Path, help="JSON incident evidence bundle")
    cli.add_argument(
        "--out", type=Path, required=True, help="new artifact directory (must not exist)"
    )
    cli.add_argument(
        "--demo-responses", type=Path, help="replay synthetic responses without API calls"
    )
    cli.add_argument(
        "--budget", type=float, default=2.0, help="total approximate SDK budget in USD"
    )
    cli.add_argument("--timeout", type=float, default=180, help="per-agent timeout in seconds")
    cli.add_argument("--max-turns", type=int, default=12)
    cli.add_argument("--model", help="Claude model ID; defaults to SDK default")
    return cli


def main():
    args = parser().parse_args()
    try:
        if args.out.exists():
            raise ValueError("output directory already exists; choose a new path")
        bundle = load_bundle(args.bundle)
        limits = Limits(args.budget, args.timeout, args.max_turns, args.model)
        backend = DemoBackend(args.demo_responses) if args.demo_responses else ClaudeBackend(limits)
        mode = "demo" if args.demo_responses else "live"
        print(f"Faultline · {mode} · {len(bundle.evidence)} evidence records", file=sys.stderr)
        run = asyncio.run(
            investigate(bundle, backend, mode=mode, event=lambda e: print(e, file=sys.stderr))
        )
        write_artifacts(args.out, run, bundle)
        print(args.out / "report.md")
    except (Exception, KeyboardInterrupt) as exc:
        print(f"Investigation failed: {exc}", file=sys.stderr)
        if isinstance(exc, BaseExceptionGroup):
            for cause in exc.exceptions:
                print(f"  {type(cause).__name__}: {cause}", file=sys.stderr)
        raise SystemExit(130 if isinstance(exc, KeyboardInterrupt) else 1) from None
