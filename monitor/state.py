"""Pure incident state machine, independent of the database."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Transition:
    status: str
    failures: int
    event: str | None  # "down" opens an incident, "up" resolves it


def next_state(status: str, failures: int, ok: bool, threshold: int) -> Transition:
    if ok:
        return Transition("up", 0, "up" if status == "down" else None)
    failures += 1
    if status != "down" and failures >= threshold:
        return Transition("down", failures, "down")
    return Transition(status, failures, None)
