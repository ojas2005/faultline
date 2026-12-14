import argparse
import asyncio
import json
import sys
from pathlib import Path

from .agents import ClaudeBackend, Limits
from .demo import DemoBackend
from .evidence import load_bundle
from .inspection import inspect_bundle
from .integrity import verify_artifacts
from .pipeline import investigate
from .report import write_artifacts
from .selection import parse_boundary, select_bundle


def parser():
    cli = argparse.ArgumentParser(description="Evidence-first, multi-agent incident investigation")
    cli.add_argument("bundle", type=Path, help="JSON incident evidence bundle")
    cli.add_argument(
        "--out", type=Path, help="new artifact directory (required for investigations)"
    )
    cli.add_argument("--inspect", action="store_true", help="inspect locally without model calls")
    cli.add_argument("--service", action="append", help="include service; may be repeated")
    cli.add_argument(
        "--kind", action="append", choices=["log", "metric", "deployment", "topology", "runbook"]
    )
    cli.add_argument("--since", help="inclusive timezone-aware ISO timestamp")
    cli.add_argument("--until", help="inclusive timezone-aware ISO timestamp")
    cli.add_argument(
        "--demo-responses", type=Path, help="replay synthetic responses without API calls"
    )
    cli.add_argument(
        "--budget", type=float, default=2.0, help="total approximate SDK budget in USD"
    )
    cli.add_argument(
        "--timeout",
        type=float,
        default=180,
        help="whole coordinator investigation timeout in seconds",
    )
    cli.add_argument("--max-turns", type=int, default=12)
    cli.add_argument("--model", help="Claude model ID; defaults to SDK default")
    return cli


def prepare_bundle(args):
    return select_bundle(
        load_bundle(args.bundle),
        services=args.service,
        kinds=args.kind,
        since=parse_boundary(args.since),
        until=parse_boundary(args.until),
    )


def execute(args) -> None:
    bundle = prepare_bundle(args)
    if args.inspect:
        print(json.dumps(inspect_bundle(bundle), indent=2))
        return
    if args.out is None:
        raise ValueError("--out is required for an investigation")
    if args.out.exists():
        raise ValueError("output directory already exists; choose a new path")
    limits = Limits(args.budget, args.timeout, args.max_turns, args.model)
    backend = DemoBackend(args.demo_responses) if args.demo_responses else ClaudeBackend(limits)
    mode = "demo" if args.demo_responses else "live"
    print(f"Faultline · {mode} · {len(bundle.evidence)} evidence records", file=sys.stderr)
    run = asyncio.run(
        investigate(bundle, backend, mode=mode, event=lambda e: print(e, file=sys.stderr))
    )
    write_artifacts(args.out, run, bundle)
    print(args.out / "report.md")


def describe_error(exc: BaseException) -> list[str]:
    if isinstance(exc, BaseExceptionGroup):
        return [line for cause in exc.exceptions for line in describe_error(cause)]
    return [f"{type(exc).__name__}: {exc}"]


def main():
    args = parser().parse_args()
    try:
        execute(args)
    except (Exception, KeyboardInterrupt) as exc:
        for line in describe_error(exc):
            print(f"Investigation failed: {line}", file=sys.stderr)
        raise SystemExit(130 if isinstance(exc, KeyboardInterrupt) else 1) from None


def verify_main():
    cli = argparse.ArgumentParser(description="Verify a saved Faultline dossier locally")
    cli.add_argument("directory", type=Path)
    args = cli.parse_args()
    try:
        print(json.dumps(verify_artifacts(args.directory), indent=2))
    except Exception as exc:
        print(f"Verification failed: {exc}", file=sys.stderr)
        raise SystemExit(1) from None
