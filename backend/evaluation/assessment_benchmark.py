"""Budgeted live assessment benchmark; no live calls unless --live is provided."""

import argparse
import asyncio
import hashlib
import io
import json
import os
import runpy
import subprocess
import sys
import tarfile
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
CASES = Path(__file__).with_name("assessment_cases.json")
rate_snapshot = runpy.run_path(str(ROOT / "app/services/provider_limits.py"))["rate_snapshot"]


def stop_for_cooldown(result):
    return result.get("error") == "provider_rate_limit" or any(
        event["status"] == 429
        and (
            event["limits"]["kind"] in {"tokens_per_day", "requests_per_day"}
            or event["limits"].get("retry_after_seconds", 0) > 30
        )
        for event in result.get("http_events", [])
    )


async def worker(case, count, budget, verifier_model=None):
    import httpx
    from groq import AsyncGroq

    from app.config import Settings
    from app.errors import AppError
    from app.services.llm_service import LLMService

    metrics = {"requests": 0, "input_tokens": 0, "output_tokens": 0, "rate_limits": 0}
    stages = []
    validation_failures = []
    http_events = []
    pending = {}
    active_stage = None
    from pydantic import ValidationError

    def parsed_error(stage, error):
        if isinstance(error, ValidationError):
            known = {
                "Each evidence quote must be copied verbatim from the original source": "quote",
                "Explain why the source cannot support the target cognitive allocation": (
                    "allocation"
                ),
                "Each distractor needs a misconception and selection reason": "distractor_metadata",
                "Use a plan requested by the application": "plan_reference",
                "Generate each requested plan exactly once": "plan_coverage",
                "Do not repeat plan IDs": "plan_coverage",
                "Options must be distinct and cannot use all/none of the above": (
                    "option_uniqueness"
                ),
            }
            validation_failures.append(
                {
                    "stage": stage,
                    "types": sorted({item["type"] for item in error.errors(include_input=False)}),
                    "count": error.error_count(),
                    "rules": sorted(
                        {
                            known.get(str(item.get("ctx", {}).get("error")), "schema")
                            for item in error.errors(include_input=False)
                        }
                    ),
                }
            )

    async def on_request(request):
        if metrics["requests"] >= budget:
            raise AppError(429, "benchmark_budget", "Benchmark request budget exhausted.")
        metrics["requests"] += 1
        body = json.loads(request.content)
        pending["prompt_characters"] = len(json.dumps(body.get("messages", []), ensure_ascii=False))

    async def on_response(response):
        metrics["rate_limits"] += int(response.status_code == 429)
        await response.aread()
        try:
            body = response.json()
        except ValueError:
            body = {}
        event = {
            "stage": active_stage,
            "status": response.status_code,
            "limits": rate_snapshot(response.headers, body),
        }
        event.update(pending)
        http_events.append(event)
        if response.is_success:
            usage = body.get("usage") or {}
            event["input_tokens"] = usage.get("prompt_tokens") or 0
            event["output_tokens"] = usage.get("completion_tokens") or 0
            metrics["input_tokens"] += usage.get("prompt_tokens") or 0
            metrics["output_tokens"] += usage.get("completion_tokens") or 0

    def sdk(**kwargs):
        client = kwargs.pop("http_client", None) or httpx.AsyncClient(timeout=kwargs["timeout"])
        client.event_hooks.setdefault("request", []).append(on_request)
        client.event_hooks.setdefault("response", []).append(on_response)
        return AsyncGroq(**kwargs, http_client=client)

    overrides = {"groq_verifier_model": verifier_model} if verifier_model else {}
    service = LLMService(Settings(_env_file=ROOT / ".env", **overrides))
    create = service._create

    async def measured(*args, **kwargs):
        nonlocal active_stage
        start = perf_counter()
        stage = kwargs.get("stage")
        active_stage = stage
        try:
            result = await create(*args, **kwargs)
            stages.append(
                {
                    "stage": stage,
                    "seconds": round(perf_counter() - start, 3),
                    "result": result.model_dump(mode="json"),
                }
            )
            return result
        except AppError as exc:
            stages.append(
                {"stage": stage, "seconds": round(perf_counter() - start, 3), "error": exc.code}
            )
            raise

    service._create = measured
    start = perf_counter()
    try:
        with (
            patch("app.services.llm_service.AsyncGroq", side_effect=sdk),
            patch(
                "app.services.llm_service.log_parse_error",
                side_effect=parsed_error,
            ),
        ):
            batch = await service.generate(case["text"], count, case["difficulty"])
        result = {"questions": batch.model_dump(mode="json")["questions"]}
    except AppError as exc:
        result = {"error": exc.code}
    result.update(
        seconds=round(perf_counter() - start, 3),
        usage=metrics,
        stages=stages,
        model=service.settings.groq_model,
        verifier_model=service.settings.groq_verifier_model or service.settings.groq_model,
        validation_failures=validation_failures,
        http_events=http_events,
    )
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--ids", nargs="+", default=["gradient", "tcp", "oop"])
    parser.add_argument("--count", type=int, choices=[1, *range(5, 21)], default=1)
    parser.add_argument("--repeats", type=int, choices=range(1, 6), default=1)
    parser.add_argument("--max-requests", type=int, default=30)
    parser.add_argument("--pause", type=float, default=45)
    parser.add_argument(
        "--verifier-model", help="Optional separate Groq verifier for this run only."
    )
    parser.add_argument("--source-root", type=Path, default=ROOT)
    parser.add_argument(
        "--revision", help="Compare a local Git commit without changing the checkout."
    )
    parser.add_argument("--output", type=Path)
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        sys.path.insert(0, str(args.source_root.resolve()))
        case = json.loads(sys.stdin.read())
        print(
            json.dumps(
                asyncio.run(worker(case, args.count, args.max_requests, args.verifier_model))
            )
        )
        return
    fixtures = json.loads(CASES.read_text(encoding="utf-8"))
    if not args.live:
        print(
            json.dumps(
                {
                    "mode": "offline_inventory",
                    "cases": len(fixtures),
                    "subjects": [item["id"] for item in fixtures],
                    "live_calls": 0,
                }
            )
        )
        return
    if not args.output or args.max_requests < 1:
        parser.error("--live needs --output and a positive --max-requests")
    snapshot = None
    if args.revision:
        if args.revision.startswith("-"):
            parser.error("invalid revision")
        revision = subprocess.check_output(
            ["git", "rev-parse", "--verify", args.revision + "^{commit}"],
            cwd=ROOT.parent,
            text=True,
        ).strip()
        archive = subprocess.check_output(
            ["git", "archive", "--format=tar", revision, "backend/app"],
            cwd=ROOT.parent,
        )
        snapshot = tempfile.TemporaryDirectory(prefix="skill-tree-benchmark-")
        args.source_root = Path(snapshot.name)
        with tarfile.open(fileobj=io.BytesIO(archive)) as files:
            for item in files.getmembers():
                if not item.isfile():
                    continue
                path = Path(item.name)
                if ".." in path.parts or not path.as_posix().startswith("backend/app/"):
                    raise SystemExit("Unexpected file in baseline source archive.")
                target = args.source_root / path.relative_to("backend")
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(files.extractfile(item).read())
    known = {item["id"]: item for item in fixtures}
    if set(args.ids) - known.keys():
        parser.error("unknown fixture ID")
    report = {
        "count": args.count,
        "results": [],
        "semantic_judgments": "not independently scored",
        "started_utc": datetime.now(UTC).isoformat(),
        "source_fingerprint": hashlib.sha256(
            b"".join(
                path.relative_to(args.source_root).as_posix().encode() + path.read_bytes()
                for path in sorted((args.source_root / "app").rglob("*.py"))
            )
        ).hexdigest(),
    }
    remaining = args.max_requests
    stop = False
    for repeat in range(args.repeats):
        for case_id in args.ids:
            if remaining <= 0:
                break
            command = [
                sys.executable,
                str(Path(__file__).resolve()),
                "--worker",
                "--count",
                str(args.count),
                "--max-requests",
                str(remaining),
                "--source-root",
                str(args.source_root),
            ]
            if args.verifier_model:
                command.extend(["--verifier-model", args.verifier_model])
            completed = subprocess.run(
                command,
                input=json.dumps(known[case_id]),
                capture_output=True,
                text=True,
                timeout=150,
                env={**os.environ, "PYTHONIOENCODING": "utf-8"},
            )
            if completed.returncode:
                raise SystemExit(
                    "Benchmark worker failed; inspect locally without publishing credentials."
                )
            result = json.loads(completed.stdout)
            remaining -= result["usage"]["requests"]
            report["results"].append({"id": case_id, "repeat": repeat + 1, **result})
            if stop_for_cooldown(result):
                report["stopped_reason"] = "provider_cooldown"
                stop = True
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(
                json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
            print(
                case_id,
                result.get("error", "returned"),
                result["seconds"],
                result["usage"],
                flush=True,
            )
            if stop:
                break
            if args.pause and (case_id != args.ids[-1] or repeat != args.repeats - 1):
                import time

                time.sleep(args.pause)
        if stop:
            break
    report["unattempted_cases"] = [
        {"id": case_id, "repeat": repeat + 1}
        for repeat in range(args.repeats)
        for case_id in args.ids
        if not any(
            row["id"] == case_id and row["repeat"] == repeat + 1 for row in report["results"]
        )
    ]
    args.output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    if snapshot:
        snapshot.cleanup()


if __name__ == "__main__":
    main()
