"""Opt-in live comparison; run from backend with python -m evaluation.run."""

import argparse
import asyncio
import json
import logging
import subprocess
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

import httpx
from groq import AsyncGroq

from app.config import Settings
from app.errors import AppError
from app.services.llm_service import LLMService

BASELINE = "4a630626fc45bebde8cc10c00ab50b89f35407ed"
ROOT = Path(__file__).resolve().parents[2]


def load_baseline():
    # Load the pinned, trusted local repository revision without changing the checkout.
    code = subprocess.check_output(
        ["git", "show", f"{BASELINE}:backend/app/services/llm_service.py"], cwd=ROOT
    )
    namespace = {"__name__": "quiz_eval_baseline"}
    exec(compile(code, f"<git:{BASELINE}>", "exec"), namespace)
    return namespace["LLMService"]


def measure_usage(metrics):
    async def measure(response):
        metrics["requests"] += 1
        if response.status_code == 429:
            metrics["rate_limits"] += 1
        if response.is_success:
            await response.aread()
            usage = response.json().get("usage") or {}
            for key in ("prompt_tokens", "completion_tokens"):
                metrics[key] += usage.get(key) or 0

    return measure


async def compare(args):
    settings = Settings()
    if not settings.groq_api_key.get_secret_value():
        raise SystemExit("Configure GROQ_API_KEY in backend/.env to run the live evaluation.")
    previous, improved = load_baseline()(settings), LLMService(settings)
    passages = json.loads(Path(__file__).with_name("passages.json").read_text(encoding="utf-8"))
    if args.ids:
        known = {row["id"] for row in passages}
        if set(args.ids) - known:
            raise SystemExit("Unknown passage ID. See evaluation/passages.json.")
        passages = [row for row in passages if row["id"] in args.ids]
    report = {
        "model": settings.groq_model,
        "baseline_commit": BASELINE,
        "count": args.count,
        "difficulty": args.difficulty,
        "results": [],
    }
    for passage in passages:
        row = {"id": passage["id"]}
        pipelines = (("baseline", previous), ("improved", improved))
        if args.pipeline != "both":
            pipelines = tuple(item for item in pipelines if item[0] == args.pipeline)
        for label, service in pipelines:
            start = perf_counter()
            metrics = {"requests": 0, "rate_limits": 0, "prompt_tokens": 0, "completion_tokens": 0}

            def measured_sdk(metrics=metrics, **kwargs):
                return AsyncGroq(
                    **kwargs,
                    http_client=httpx.AsyncClient(
                        timeout=kwargs["timeout"],
                        event_hooks={"response": [measure_usage(metrics)]},
                    ),
                )

            try:
                if label == "baseline":
                    with patch.dict(service.generate.__func__.__globals__, AsyncGroq=measured_sdk):
                        batch = await service.generate(passage["text"], args.count)
                else:
                    with patch("app.services.llm_service.AsyncGroq", side_effect=measured_sdk):
                        batch = await service.generate(passage["text"], args.count, args.difficulty)
                result = {"questions": batch.model_dump()["questions"]}
            except AppError as exc:
                result = {"error": exc.code}
            result["seconds"] = round(perf_counter() - start, 3)
            result["usage"] = metrics
            row[label] = result
            print(passage["id"], label, result.get("error", "ok"), result["seconds"], flush=True)
            if args.pause and (label != pipelines[-1][0] or passage is not passages[-1]):
                await asyncio.sleep(args.pause)
        report["results"].append(row)
        args.output.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ids", nargs="+", help="Run only these passage IDs (default: all ten).")
    parser.add_argument("--count", type=int, choices=(1, *range(5, 21)), default=5)
    parser.add_argument("--difficulty", choices=("easy", "medium", "hard"), default="medium")
    parser.add_argument("--pipeline", choices=("both", "baseline", "improved"), default="both")
    parser.add_argument("--pause", type=float, default=0, help="Seconds between pipeline runs.")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.count == 1 and args.pipeline != "improved":
        parser.error("the pinned batch baseline requires 5–20; use --pipeline improved for one")
    logging.basicConfig(level=logging.INFO, format="%(name)s %(message)s")
    # Keep transport logs and provider responses out of the evaluation console.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    asyncio.run(compare(args))


if __name__ == "__main__":
    main()
