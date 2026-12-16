from dataclasses import asdict, dataclass


@dataclass
class Course:
    """교육과정에 있는 과목 하나."""

    code: str
    name: str
    credits: int
    category: str          # 전공필수 / 전공선택 / 교양필수 / 교양선택 / 일반선택
    year: int | None = None      # 권장 학년
    semester: int | None = None  # 권장 학기 (1, 2)
    note: str = ""

    @classmethod
    def from_dict(cls, d: dict) -> "Course":
        return cls(
            code=d["code"],
            name=d["name"],
            credits=int(d["credits"]),
            category=d["category"],
            year=d.get("year"),
            semester=d.get("semester"),
            note=d.get("note", ""),
        )

    def to_dict(self) -> dict:
        d = asdict(self)
        if not d["note"]:
            d.pop("note")
        return d
