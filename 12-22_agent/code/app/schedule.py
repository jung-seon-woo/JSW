"""규정 문서의 일정표를 읽어, 어떤 시점에 무엇이 열려 있는지 코드로 계산한다."""
import re
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
DATE = r"(?:(\d{4})\.)?(\d{1,2})\.(\d{1,2})\([월화수목금토일]\)(?: (\d{2}):(\d{2}))?"
ROW = re.compile(rf"^\| ([^|]+?) \| {DATE}(?: ~ (?:{DATE}|(\d{{2}}):(\d{{2}})))? \|$", re.M)


def load_schedule(text: str) -> list[tuple[str, datetime, datetime, str]]:
    section = text.split("## 1.", 1)[1].split("\n## ", 1)[0]
    periods = []
    for m in ROW.finditer(section):
        name, y, mo, d, h, mi, y2, mo2, d2, h2, mi2, h3, mi3 = m.groups()
        start = datetime(int(y), int(mo), int(d), int(h or 0), int(mi or 0), tzinfo=KST)
        if mo2:
            end = datetime(int(y2 or y), int(mo2), int(d2), int(h2 or 23), int(mi2 or 59), tzinfo=KST)
        else:
            end = start.replace(hour=int(h3 or 23), minute=int(mi3 or 59))
        periods.append((name, start, end, m[0].split("|")[2].strip()))
    rows = len([l for l in section.splitlines() if l.startswith("| ")]) - 1  # 제목 줄 제외
    if not periods or len(periods) != rows:
        raise ValueError(f"일정표 {rows}줄 중 {len(periods)}줄만 읽었습니다. 표 형식을 확인하세요.")
    return periods


def schedule_status(periods, when: str, now: datetime | None = None) -> dict:
    if when.strip().lower() == "now":
        at = now or datetime.now(KST)
    else:
        at = datetime.fromisoformat(when.strip())
        at = at.astimezone(KST) if at.tzinfo else at.replace(tzinfo=KST)
    groups = {"진행 중": [], "예정": [], "종료": []}
    for name, start, end, label in periods:
        state = "예정" if at < start else "종료" if at > end else "진행 중"
        groups[state].append(f"{name}: {label}")
    return {"기준 시각": f"{at:%Y-%m-%d %H:%M}"} | groups
