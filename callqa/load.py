"""Load calls in Retell's format.

Retell's "get call" API (and its call_analyzed webhook) returns a call object whose
`transcript_object` is a list of utterances:

    {"role": "agent" | "user", "content": "...", "words": [{"word": "Hi", "start": 0.42, "end": 0.61}, ...]}

Word times are seconds from the start of the call. That is all this tool needs.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Turn:
    index: int
    role: str            # "agent" or "user"
    text: str
    start: float         # first word start, seconds
    end: float           # last word end, seconds
    words: list = field(default_factory=list)

    @property
    def word_count(self) -> int:
        return len(self.words) or len(self.text.split())


@dataclass
class Call:
    call_id: str
    turns: list
    duration: float
    meta: dict = field(default_factory=dict)

    def agent_turns(self):
        return [t for t in self.turns if t.role == "agent"]

    def user_turns(self):
        return [t for t in self.turns if t.role == "user"]


def call_from_retell(obj: dict) -> Call:
    turns = []
    for i, u in enumerate(obj.get("transcript_object") or []):
        words = u.get("words") or []
        if words:
            start, end = float(words[0]["start"]), float(words[-1]["end"])
        else:  # transcript without word timings: keep order, no timing checks possible
            start = end = 0.0
        role = "agent" if u.get("role") == "agent" else "user"
        turns.append(Turn(i, role, (u.get("content") or "").strip(), start, end, words))
    if obj.get("start_timestamp") and obj.get("end_timestamp"):
        duration = (obj["end_timestamp"] - obj["start_timestamp"]) / 1000
    else:
        duration = max((t.end for t in turns), default=0.0)
    meta = {k: obj.get(k) for k in ("agent_id", "call_status", "from_number", "recording_url") if obj.get(k)}
    return Call(obj.get("call_id") or "unknown", turns, duration, meta)


def load_calls(path: str | Path) -> list:
    """A Retell call JSON file, a JSON list of calls, or a folder of call JSON files."""
    p = Path(path)
    files = sorted(p.glob("*.json")) if p.is_dir() else [p]
    calls = []
    for f in files:
        data = json.loads(f.read_text())
        for obj in data if isinstance(data, list) else [data]:
            calls.append(call_from_retell(obj))
    return calls
