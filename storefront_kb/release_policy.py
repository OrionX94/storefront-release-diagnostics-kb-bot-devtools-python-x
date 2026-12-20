from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


class RankedRunbook(Protocol):
    source_id: str
    text: str
    release_action: str


@dataclass(frozen=True)
class ReleaseDecision:
    release_id: str
    action: str
    diagnostic: str
    source_id: str | None


def decide_release(release_id: str, matches: list[RankedRunbook]) -> ReleaseDecision:
    if not matches:
        return ReleaseDecision(
            release_id=release_id,
            action="review",
            diagnostic="No matching runbook was found; route this build to release review.",
            source_id=None,
        )
    best = matches[0]
    action = best.release_action if best.release_action in {"hold", "proceed"} else "review"
    return ReleaseDecision(
        release_id=release_id,
        action=action,
        diagnostic=best.text,
        source_id=best.source_id,
    )

