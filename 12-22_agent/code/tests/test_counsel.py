import json
from datetime import datetime

import pytest

from app.agent import Agent
from app.profiles import KNOWLEDGE, mask_pii
from app.providers import Router
from app.schedule import KST, load_schedule, schedule_status
from app.store import Store
from tests.test_agent import ok, provider

PERIODS = load_schedule(KNOWLEDGE.read_text(encoding="utf-8"))


def names(when, state="진행 중"):
    return [x.split(":")[0] for x in schedule_status(PERIODS, when)[state]]


def test_schedule_table_fully_parsed():
    assert len(PERIODS) == 14


@pytest.mark.parametrize("when,expected", [
    ("2027-02-23 10:00", ["본 수강신청 3학년", "등록금 납부"]),
    ("2027-02-23 09:59", ["등록금 납부"]),
    ("2027-02-23 17:01", ["등록금 납부"]),
    ("2027-02-16 03:00", ["장바구니(예비수강신청)"]),
    ("2027-03-08 17:00", ["수강정정"]),
    ("2027-03-08 23:00", []),
    ("2027-03-11 20:00", ["폐강 과목 수강생 추가 정정"]),
])
def test_schedule_boundaries(when, expected):
    assert names(when) == expected


def test_schedule_now_uses_korean_time():
    assert schedule_status(PERIODS, "now", datetime(2026, 12, 22, tzinfo=KST))["진행 중"] == []
    assert schedule_status(PERIODS, "now")["기준 시각"] == f"{datetime.now(KST):%Y-%m-%d %H:%M}"


def test_mask_pii():
    text, found = mask_pii("학번 20241234, 010-1234-5678, a.b@c.ac.kr, 900101-1234567")
    assert set(found) == {"학번", "전화번호", "이메일", "주민번호"} and not any(c.isdigit() for c in text)
    assert mask_pii("02-000-1234로 전화, 2027.2.23, 21학점")[1] == []


def test_counsel_masks_before_sending_and_storing(tmp_path):
    import asyncio
    g, store = provider("gemini", [ok("네")]), Store(tmp_path / "t.db")
    out = asyncio.run(Agent(Router([g]), store, "counsel").run("session-1", "학번 20241234인데요", False))
    assert out["masked"] == ["학번"]
    assert "20241234" not in json.dumps(g.seen) + json.dumps(store.history("counsel:session-1"))
    assert [t["function"]["name"] for t in g.seen[0]["tools"]] == ["check_schedule"]
    assert store.history("session-1") == []
