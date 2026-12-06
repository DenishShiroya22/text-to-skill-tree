"""Measure actual Instructor request sizes using simulated HTTP; never calls Groq."""

import argparse
import asyncio
import hashlib
import io
import json
import os
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


async def worker(data):
    import httpx
    from groq import AsyncGroq

    from app.config import Settings
    from app.services.llm_service import LLMService

    records = []
    stages = ["analysis", "draft", "review", "feedback_review"]

    def handler(request):
        body = json.loads(request.content)
        index = len(records)
        if index >= 4:
            raise RuntimeError("Replay unexpectedly needed a retry; inspect fixture compatibility.")
        records.append(
            {
                "stage": stages[index],
                "message_characters": len(
                    json.dumps(body["messages"], ensure_ascii=False, separators=(",", ":"))
                ),
            }
        )
        result = data["outputs"][index]
        schema_text = body["messages"][0]["content"]
        if index == 0:
            notes = json.loads(body["messages"][1]["content"]).get("original_notes")
            if isinstance(notes, list):
                for concept in result["concepts"]:
                    quote = concept.pop("evidence")
                    concept["evidence_id"] = next(
                        note["id"] for note in notes if note["text"] == quote
                    )
                for plan in result["planned_questions"]:
                    plan["supporting_concept_ids"] = [
                        i for i in plan.pop("evidence_ids") if i != plan["concept_id"]
                    ]
        if index == 2:
            for review, question in zip(
                result["reviews"],
                json.loads(body["messages"][1]["content"])["questions"],
                strict=True,
            ):
                key = next(
                    option["id"]
                    for option in question["options"]
                    if option["text"] == "Follow the negative gradient."
                )
                review["defensible_option_ids"] = [key]
                if "option_checks" in schema_text:
                    review["option_checks"] = [
                        {
                            "id": option["id"],
                            "verdict": "entailed" if option["id"] == key else "contradicted",
                            "reason": "Use the stated update direction.",
                            "evidence_quote": data["quote"],
                            "missing_assumptions": [],
                        }
                        for option in question["options"]
                    ]
                else:
                    review.pop("option_checks", None)
        if index == 3 and "answer_supported" not in schema_text:
            result = {
                "reviews": [
                    {"question_number": item["question_number"], "repair": None}
                    for item in result["reviews"]
                ]
            }
        return httpx.Response(
            200,
            json={
                "id": "offline-replay",
                "object": "chat.completion",
                "created": 1,
                "model": body["model"],
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": json.dumps(result)},
                        "finish_reason": "stop",
                    }
                ],
            },
        )

    def sdk(**kwargs):
        return AsyncGroq(
            api_key="offline-only",
            max_retries=0,
            http_client=httpx.AsyncClient(
                transport=httpx.MockTransport(handler),
                event_hooks=kwargs["http_client"].event_hooks,
            ),
        )

    with patch("app.services.llm_service.AsyncGroq", side_effect=sdk):
        batch = await LLMService(Settings(_env_file=None, groq_api_key="offline-only")).generate(
            data["source"], 5
        )
    return {
        "mode": "offline_mock_transport",
        "provider_calls": 0,
        "simulated_http_requests": len(records),
        "returned_fixture_items": len(batch.questions),
        "source_characters": len(data["source"]),
        "total_message_characters": sum(item["message_characters"] for item in records),
        "stages": records,
        "tokens": "Not measured; characters are not tokens.",
        "quality": "Scripted approvals are not an educational quality evaluation.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision")
    parser.add_argument("--long", action="store_true")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--worker", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        sys.path.insert(0, str(args.worker.resolve()))
        print(json.dumps(asyncio.run(worker(json.load(sys.stdin)))))
        return
    sys.path.insert(0, str(ROOT))
    from tests.quality_fixtures import (
        SOURCE,
        analysis_payload,
        draft_payload,
        feedback_review_payload,
        provider_json,
        review_payload,
    )

    request = {"messages": [{}, {"content": json.dumps({"question_count": 5})}]}
    plans = json.loads(provider_json(analysis_payload(), request))
    request["messages"][1]["content"] = json.dumps({"plans": plans["planned_questions"]})
    source = SOURCE
    if args.long:
        paragraphs = [("Supplementary context paragraph " + str(i) + ". ") * 24 for i in range(12)]
        paragraphs[5] = SOURCE
        source = "\n\n".join(paragraphs)
    data = {
        "source": source,
        "quote": SOURCE,
        "outputs": [
            plans,
            json.loads(provider_json(draft_payload(5), request)),
            review_payload(5).model_dump(),
            feedback_review_payload(5).model_dump(),
        ],
    }
    with tempfile.TemporaryDirectory(prefix="assessment-replay-") as directory:
        source_root = ROOT
        revision = None
        if args.revision:
            if args.revision.startswith("-"):
                parser.error("Invalid revision")
            revision = subprocess.check_output(
                ["git", "rev-parse", "--verify", args.revision + "^{commit}"],
                cwd=ROOT.parent,
                text=True,
            ).strip()
            archive = subprocess.check_output(
                ["git", "archive", "--format=tar", revision, "backend/app"], cwd=ROOT.parent
            )
            source_root = Path(directory)
            with tarfile.open(fileobj=io.BytesIO(archive)) as files:
                for item in files.getmembers():
                    if not item.isfile():
                        continue
                    path = Path(item.name)
                    if ".." in path.parts or not path.as_posix().startswith("backend/app/"):
                        raise RuntimeError("Unexpected archive path")
                    target = source_root / path.relative_to("backend")
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(files.extractfile(item).read())
        process = subprocess.run(
            [sys.executable, str(Path(__file__).resolve()), "--worker", str(source_root)],
            input=json.dumps(data),
            capture_output=True,
            text=True,
            timeout=60,
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        )
        if process.returncode:
            raise SystemExit("Offline replay failed; inspect locally. No provider calls were made.")
        result = {
            **json.loads(process.stdout),
            "revision": revision or "working_tree",
            "source_fingerprint": hashlib.sha256(
                b"".join(
                    path.relative_to(source_root).as_posix().encode() + path.read_bytes()
                    for path in sorted((source_root / "app").rglob("*.py"))
                )
            ).hexdigest(),
        }
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(result))


if __name__ == "__main__":
    main()
