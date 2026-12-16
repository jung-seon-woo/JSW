from dataclasses import dataclass, field


@dataclass
class CreditRule:
    """이수구분 묶음별 최소 학점 (예: 전공 60학점)."""

    key: str
    label: str
    categories: list[str]
    min_credits: int
    verified: bool = False
    note: str = ""


@dataclass
class RequiredItem:
    """반드시 들어야 하는 교양 (과목명에 keywords 중 하나가 들어가면 인정)."""

    label: str
    keywords: list[str]
    min_credits: int
    verified: bool = False
    note: str = ""


@dataclass
class Certification:
    """학점 외 졸업 요건 (봉사, 졸업인증 등) - 체크박스로 관리."""

    key: str
    label: str
    verified: bool = False


@dataclass
class Requirements:
    total_credits: int
    total_verified: bool
    credit_rules: list[CreditRule]
    required_liberal: list[RequiredItem]
    certifications: list[Certification]
    raw: dict = field(default_factory=dict, repr=False)  # 원본 JSON (저장 시 다른 필드 보존)

    @property
    def all_verified(self) -> bool:
        return (
            self.total_verified
            and all(r.verified for r in self.credit_rules)
            and all(r.verified for r in self.required_liberal)
        )

    @classmethod
    def from_dict(cls, d: dict) -> "Requirements":
        return cls(
            total_credits=int(d["total_credits"]),
            total_verified=d.get("total_verified", False),
            credit_rules=[CreditRule(**r) for r in d.get("credit_rules", [])],
            required_liberal=[RequiredItem(**r) for r in d.get("required_liberal", [])],
            certifications=[Certification(**c) for c in d.get("certifications", [])],
            raw=d,
        )

    def to_dict(self) -> dict:
        from dataclasses import asdict

        d = dict(self.raw)
        d["total_credits"] = self.total_credits
        d["total_verified"] = self.total_verified
        d["credit_rules"] = [asdict(r) for r in self.credit_rules]
        d["required_liberal"] = [asdict(r) for r in self.required_liberal]
        d["certifications"] = [asdict(c) for c in self.certifications]
        return d
