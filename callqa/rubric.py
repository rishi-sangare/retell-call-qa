"""Did the agent follow the sales process? Checked against a rubric file you can edit.

Each step lists phrases that count as the agent doing it. Objections are handled
turn by turn: when the caller raises one, the agent's *next* turn must acknowledge it
and steer back to the appointment, not carry on reading the script.

These checks are deliberately simple and explainable: every pass or fail points at the
exact line that caused it. For fuzzier judgements (tone, empathy) swap in an LLM judge
per step; the report format stays the same.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path


@dataclass
class StepResult:
    step: str
    label: str
    weight: int
    passed: bool
    evidence: str          # the line that passed it, or why it failed
    at: float | None = None


@dataclass
class ObjectionResult:
    kind: str
    at: float
    caller: str
    agent_reply: str
    handled: bool
    why: str


def load_rubric(path: str | Path) -> dict:
    return json.loads(Path(path).read_text())


def _rx(phrases):
    return re.compile("|".join(f"(?:{p})" for p in phrases), re.I)


def score_steps(call, rubric) -> list:
    results = []
    agent = call.agent_turns()
    for step in rubric["steps"]:
        rx = _rx(step["agent_says"])
        within = step.get("within_first_agent_turns")
        pool = agent[:within] if within else agent
        if step.get("only_if_caller_mentions"):
            trig = _rx(step["only_if_caller_mentions"])
            if not any(trig.search(t.text) for t in call.user_turns()):
                results.append(StepResult(step["id"], step["label"], step["weight"], True,
                                          "not needed on this call (caller never mentioned it)"))
                continue
        hit = next((t for t in pool if rx.search(t.text)), None)
        if hit:
            m = rx.search(hit.text)
            snippet = hit.text[max(0, m.start() - 40): m.end() + 50].strip()
            results.append(StepResult(step["id"], step["label"], step["weight"], True,
                                      f'"...{snippet}..."', hit.start))
        else:
            where = f"in the first {within} agent turns" if within else "anywhere in the call"
            results.append(StepResult(step["id"], step["label"], step["weight"], False,
                                      f"never happened {where}"))
    return results


def check_objections(call, rubric) -> list:
    out = []
    ack = _rx(rubric["objection_handling"]["acknowledge"])
    steer = _rx(rubric["objection_handling"]["steer_to_appointment"])
    turns = call.turns
    for i, t in enumerate(turns):
        if t.role != "user":
            continue
        for kind, phrases in rubric["objections"].items():
            if not _rx(phrases).search(t.text):
                continue
            reply = next((r for r in turns[i + 1:] if r.role == "agent"), None)
            if reply is None:
                out.append(ObjectionResult(kind, t.start, t.text, "", False, "call ended with no answer"))
                break
            a, s = bool(ack.search(reply.text)), bool(steer.search(reply.text))
            why = ("acknowledged it and steered back to booking" if a and s else
                   "acknowledged it but didn't steer back to booking" if a else
                   "steered to booking without acknowledging the concern" if s else
                   "ignored it and carried on with the script")
            out.append(ObjectionResult(kind, t.start, t.text, reply.text, a and s, why))
            break
    return out
