"""Lecture des e-mails clients (.eml)."""

from __future__ import annotations

from dataclasses import dataclass
from email import policy
from email.parser import BytesParser
from pathlib import Path


@dataclass(frozen=True)
class Email:
    id: str
    sender: str
    subject: str
    body: str


def parse_eml(path: Path) -> Email:
    msg = BytesParser(policy=policy.default).parse(path.open("rb"))
    part = msg.get_body(preferencelist=("plain", "html"))
    body = part.get_content() if part is not None else ""
    return Email(
        id=path.stem,
        sender=str(msg.get("From", "")),
        subject=str(msg.get("Subject", "")),
        body=body.strip(),
    )


def load_inbox(directory: Path) -> list[Email]:
    return [parse_eml(p) for p in sorted(directory.glob("*.eml"))]
