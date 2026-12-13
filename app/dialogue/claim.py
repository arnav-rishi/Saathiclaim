"""Claim record (matches the schema in the plan, plus a few audit fields)."""
from __future__ import annotations

import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone


@dataclass
class Field:
    value: object = ""
    confirmed: bool = False


@dataclass
class Claim:
    claim_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    language: str = "en-IN"
    policy_number: Field = field(default_factory=Field)
    vehicle_number: Field = field(default_factory=Field)
    incident_datetime: Field = field(default_factory=Field)
    location: Field = field(default_factory=Field)
    damaged_parts: Field = field(default_factory=lambda: Field(value=[]))
    third_party: dict = field(default_factory=lambda: {"involved": None, "vehicle_number": "", "vehicle_confirmed": False})
    injury: dict = field(default_factory=lambda: {"anyone_hurt": None, "halted": False, "detected_by": None, "resumed_after_safety": False})
    status: str = "in_progress"  # in_progress | halted_injury | complete
    transcript: list = field(default_factory=list)
    meta: dict = field(default_factory=lambda: {
        "incident_datetime_display": "",
        "policy_registry_match": None,     # exact | suggested_accepted | not_found
        "vehicle_registry_match": None,
        "vehicle_format_valid": None,
        "vehicle_type": None,
        "guardrail_rewrites": 0,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "completed_at": None,
    })

    def to_dict(self) -> dict:
        return asdict(self)

    @property
    def reference(self) -> str:
        return self.claim_id.split("-")[0].upper()

    def add_turn(self, role: str, text: str, **extra: object) -> None:
        self.transcript.append({"role": role, "text": text, "ts": datetime.now(timezone.utc).isoformat(), **extra})
