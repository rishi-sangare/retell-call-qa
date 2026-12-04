"""One score per call (0-100), plus the worst moment to listen to first."""
from __future__ import annotations

from dataclasses import dataclass, field

from .rubric import check_objections, score_steps
from .timing import reply_gaps, timing_findings

# Points taken off the sales score for how the call sounded.
PENALTY = {"bad": 8, "warn": 3}
OBJECTION_MISSED = 12


@dataclass
class CallScore:
    call: object
    score: int
    steps: list
    objections: list
    timing: list
    gaps: list
    booked: bool
    worst: list = field(default_factory=list)   # (seconds, text) to listen to first


def score_call(call, rubric) -> CallScore:
    steps = score_steps(call, rubric)
    objections = check_objections(call, rubric)
    timing = timing_findings(call)

    total = sum(s.weight for s in steps)
    earned = sum(s.weight for s in steps if s.passed)
    score = 100 * earned / total if total else 0
    score -= sum(PENALTY[f.severity] for f in timing)
    score -= OBJECTION_MISSED * sum(1 for o in objections if not o.handled)
    score = max(0, min(100, round(score)))

    worst = []
    for o in objections:
        if not o.handled:
            worst.append((o.at, f"Caller objected ({o.kind.replace('_', ' ')}): agent {o.why}" if o.why != 'call ended with no answer' else f"Caller objected ({o.kind.replace('_', ' ')}) and the call ended with no answer"))
    for f in timing:
        if f.severity == "bad":
            worst.append((f.at, f"{f.check.capitalize()}: {f.detail}"))
    worst.sort(key=lambda w: w[0])

    booked = any(s.step == "confirm" and s.passed for s in steps)
    return CallScore(call, score, steps, objections, timing, reply_gaps(call), booked, worst)


def fleet_summary(scores) -> dict:
    """What goes wrong most across all calls: the list to fix first."""
    counts = {}
    for cs in scores:
        for s in cs.steps:
            if not s.passed:
                counts[s.label] = counts.get(s.label, 0) + 1
        for o in cs.objections:
            if not o.handled:
                key = f"Objection not handled: {o.kind.replace('_', ' ')}"
                counts[key] = counts.get(key, 0) + 1
        for f in cs.timing:
            counts[f.check.capitalize()] = counts.get(f.check.capitalize(), 0) + 1
    gaps = [g for cs in scores for g in cs.gaps if g >= 0]
    gaps.sort()
    return {
        "calls": len(scores),
        "booked": sum(cs.booked for cs in scores),
        "avg_score": round(sum(cs.score for cs in scores) / len(scores)) if scores else 0,
        "median_reply_gap": gaps[len(gaps) // 2] if gaps else None,
        "slowest_reply_gap": gaps[-1] if gaps else None,
        "top_issues": sorted(counts.items(), key=lambda kv: -kv[1]),
    }
