"""에이전트 루프: LLM 호출 -> 도구 실행 -> 결과를 다시 LLM에 전달, 답이 나올 때까지 반복."""
import asyncio

from .profiles import build_profile, mask_pii
from .providers import Router
from .store import Store
from .tools import run_tool

MAX_STEPS = 8
HISTORY_LIMIT = 40


class Agent:
    def __init__(self, router: Router, store: Store, mode: str = "general"):
        self.router, self.store = router, store
        self.profile = build_profile(mode, store)
        self.tools = self.profile.tools

    def key(self, session: str) -> str:
        """용도가 다른 대화가 섞이지 않게 상담 대화는 따로 저장한다."""
        return session if self.profile.name == "general" else f"{self.profile.name}:{session}"

    async def run(self, session: str, text: str, allow_relay: bool) -> dict:
        text, masked = mask_pii(text) if self.profile.mask else (text, [])
        new = [{"role": "user", "content": text}]
        base = [{"role": "system", "content": self.profile.system},
                *self.store.history(self.key(session), HISTORY_LIMIT)]
        schemas = [t.schema() for t in self.tools.values()]
        steps = []
        for step in range(MAX_STEPS + 1):
            # 마지막 차례에는 도구를 주지 않아 지금까지의 결과로 답하게 한다
            offered = schemas if step < MAX_STEPS else []
            reply = await self.router.complete(base + new, offered, allow_relay)
            if not offered:
                reply.pop("tool_calls", None)
                reply["content"] = reply["content"] or "도구 호출 횟수 한도에 도달해 답을 마치지 못했습니다."
            new.append(reply)
            if not reply.get("tool_calls"):
                break
            for call in reply["tool_calls"]:
                fn = call["function"]
                result = await asyncio.to_thread(run_tool, self.tools, fn["name"], fn["arguments"])
                new.append({"role": "tool", "tool_call_id": call["id"], "content": result})
                steps.append({"tool": fn["name"], "arguments": fn["arguments"], "result": result[:500],
                              "provider": reply["_provider"]})
        # 턴이 끝났을 때만 저장한다. 중간에 실패해도 짝 없는 도구 호출이 남지 않는다
        self.store.append(self.key(session), new)
        return {"answer": reply["content"], "provider": reply["_provider"],
                "model": reply["_model"], "steps": steps, "masked": masked}
