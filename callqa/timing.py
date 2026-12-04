"""How the call *sounded*: checks that only need word timestamps, no AI.

- slow reply:   the caller finished and the agent stayed silent too long (dead air)
- talked over:  the agent started speaking while the caller was still talking
- cut off:      the caller trailed off mid-sentence and the agent jumped in almost instantly
- monologue:    one agent turn so long the caller can't get a word in
"""
from __future__ import annotations

from dataclasses import dataclass

SLOW_REPLY_WARN = 1.5     # seconds of silence after the caller stops
SLOW_REPLY_BAD = 3.0
CUT_OFF_GAP = 0.25        # agent starts within this long after an unfinished sentence
MONOLOGUE_WORDS = 45


@dataclass
class Finding:
    check: str
    severity: str          # "bad" or "warn"
    at: float              # seconds into the call
    turn: int
    detail: str
    quote: str = ""


def _ends_mid_sentence(text: str) -> bool:
    t = text.rstrip()
    return bool(t) and (t.endswith(("-", "...", "…", ",")) or t[-1].isalnum())


def timing_findings(call) -> list:
    out = []
    turns = call.turns
    for prev, cur in zip(turns, turns[1:]):
        if not (prev.has_timing and cur.has_timing):
            continue
        if prev.role == "user" and cur.role == "agent":
            gap = cur.start - prev.end
            if gap < 0:
                # first agent word that starts before the caller's last word ends
                overlap = prev.end - cur.start
                out.append(Finding("talked over caller", "bad", cur.start, cur.index,
                                   f"agent started {overlap:.1f}s before the caller finished",
                                   f'caller: "{prev.text[-80:]}"'))
            elif gap <= CUT_OFF_GAP and _ends_mid_sentence(prev.text):
                out.append(Finding("cut caller off", "warn", cur.start, cur.index,
                                   f"caller was mid-sentence; agent replied after {gap:.2f}s",
                                   f'caller: "{prev.text[-80:]}"'))
            elif gap >= SLOW_REPLY_BAD:
                out.append(Finding("dead air", "bad", prev.end, cur.index,
                                   f"{gap:.1f}s of silence before the agent answered",
                                   f'caller: "{prev.text[-80:]}"'))
            elif gap >= SLOW_REPLY_WARN:
                out.append(Finding("slow reply", "warn", prev.end, cur.index,
                                   f"{gap:.1f}s before the agent answered",
                                   f'caller: "{prev.text[-80:]}"'))
    for t in call.agent_turns():
        if t.word_count > MONOLOGUE_WORDS:
            out.append(Finding("monologue", "warn", t.start, t.index,
                               f"agent spoke {t.word_count} words in one go" + (f" ({t.end - t.start:.0f}s)" if t.has_timing else ""),
                               f'agent: "{t.text[:90]}..."'))
    return out


def reply_gaps(call) -> list:
    """Seconds between each caller turn ending and the agent's next turn starting."""
    gaps = []
    for prev, cur in zip(call.turns, call.turns[1:]):
        if prev.role == "user" and cur.role == "agent" and prev.has_timing and cur.has_timing:
            gaps.append(round(cur.start - prev.end, 2))
    return gaps
