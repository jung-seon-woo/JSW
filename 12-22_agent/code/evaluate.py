"""수강신청 상담 에이전트를 chatbot-data의 골든셋으로 채점한다.

  uv run python evaluate.py --split dev

답변은 Gemini로만 만들고(다른 모델이 섞이지 않게), 채점은 이전 실험과 같은 채점기(로컬 Claude Code sonnet)를 쓴다.
채점은 구독 사용량을 쓴다. 결과는 eval_results/에 저장한다.
"""
import argparse
import asyncio
import importlib.util
import json
import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).parent
DATA = ROOT.parent / "chatbot-data"
os.environ |= {"LLM_JUDGE_BASE_URL": "claude-code", "LLM_JUDGE_MODEL": "sonnet"}
os.environ.pop("ANTHROPIC_API_KEY", None)
sys.path[:0] = [str(ROOT)]
sys.path.append(str(DATA))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")
from app.agent import Agent  # noqa: E402
from app.providers import AllUnavailable, Router, from_env  # noqa: E402
from app.store import Store  # noqa: E402

_spec = importlib.util.spec_from_file_location("old_evaluate", DATA / "evaluate.py")
old = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(old)


async def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="dev", choices=["dev", "test", "all"])
    ap.add_argument("--ids", help="이 문항들만, 쉼표로 구분")
    ap.add_argument("--repeat", type=int, default=1)
    args = ap.parse_args()
    items = [json.loads(l) for l in (DATA / "golden_set.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    items = [i for i in items if (i["id"] in args.ids.split(",") if args.ids else args.split in ("all", i["split"]))]
    items *= args.repeat

    router = Router([from_env().providers[0]])
    agent = Agent(router, Store(Path(tempfile.mkdtemp()) / "eval.db"), "counsel")
    ask_slots, judge_slots = asyncio.Semaphore(4), asyncio.Semaphore(6)

    async def one(n, item):
        async with ask_slots:
            for attempt in range(8):
                start = time.time()
                try:
                    out = await agent.run(f"eval-{n}", item["question"], False)
                    break
                except AllUnavailable as e:
                    if attempt == 7 or "하루" in str(e):
                        raise
                    until = router._blocked.get("gemini", (0, ""))[0]
                    await asyncio.sleep(max(until - time.time(), 1) + 1)
            seconds = time.time() - start
        async with judge_slots:
            j = await asyncio.to_thread(old.judge, item, out["answer"], "v2")
        return {"id": item["id"], "category": item["category"], "question": item["question"],
                "answer": out["answer"], "model": out["model"], "tools": [s["arguments"] for s in out["steps"]],
                "seconds": round(seconds, 1), "expected_action": item["expected_action"], **old.score(item, j)}

    results = await asyncio.gather(*(one(n, i) for n, i in enumerate(items)), return_exceptions=True)
    rows = [r for r in results if isinstance(r, dict)]
    errors = [r for r in results if not isinstance(r, dict)]
    folder = ROOT / "eval_results"
    folder.mkdir(exist_ok=True)
    path = folder / f"{time.strftime('%m%d-%H%M%S')}-{args.split}.jsonl"
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    for r in rows:
        if not r["correct"]:
            print(f"\nX {r['id']} {r['question']}\n  답: {r['answer']}\n  행동 {r['judged_action']} (기대 {r['expected_action']}), "
                  f"필수 {r['include']}, 금지 {r['violations']}, 근거없음 {r['unsupported']}, 도구 {r['tools']}")
    if rows:
        print(f"\n정답 {sum(r['correct'] for r in rows)}/{len(rows)}, 평균 {sum(r['seconds'] for r in rows)/len(rows):.1f}초, "
              f"도구 사용 {sum(bool(r['tools']) for r in rows)}문항, 채점 실패 {sum(not r['judge_parse_ok'] for r in rows)}")
    print(f"오류 {len(errors)}건 {[repr(e)[:200] for e in errors[:3]]}\n저장: {path}")


asyncio.run(main())
