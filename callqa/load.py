"""Load calls from Retell, Vapi, or plain text transcripts.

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
    timed: bool = False  # turn-level start/end known even without word timings (Vapi)

    @property
    def has_timing(self) -> bool:
        return bool(self.words) or self.timed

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


AGENT_LABELS = {"agent", "ai", "assistant", "bot"}
USER_LABELS = {"user", "customer", "caller", "human", "client"}


def call_from_text(text: str, call_id: str = "transcript") -> Call:
    """A plain transcript, one speaker per line: "Agent: ..." / "User: ...".

    Also accepts AI/Assistant/Bot and Customer/Caller/Human/Client. Lines without a
    label are added to the previous turn. No timings, so only the script and
    objection checks run.
    """
    turns = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        label, sep, rest = line.partition(":")
        who = label.strip().lower()
        if sep and who in AGENT_LABELS | USER_LABELS:
            role = "agent" if who in AGENT_LABELS else "user"
            turns.append(Turn(len(turns), role, rest.strip(), 0.0, 0.0, []))
        elif turns:
            turns[-1].text += " " + line
    return Call(call_id, turns, 0.0, {"source": "plain transcript"})


def call_from_retell(obj: dict) -> Call:
    if not obj.get("transcript_object") and isinstance(obj.get("transcript"), str):
        c = call_from_text(obj["transcript"], obj.get("call_id") or "unknown")
        return c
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


VAPI_AGENT_ROLES = {"bot", "assistant"}
VAPI_USER_ROLES = {"user"}


def _iso_seconds(v):
    from datetime import datetime
    try:
        return datetime.fromisoformat(str(v).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def is_vapi(obj: dict) -> bool:
    if isinstance(obj.get("artifact"), dict):
        return True
    msgs = obj.get("messages") or []
    return any(isinstance(m, dict) and "secondsFromStart" in m for m in msgs)


def call_from_vapi(obj: dict) -> Call:
    """A Vapi call object (GET /call/{id}, or the call inside an end-of-call-report).

    Uses artifact.messages (falls back to top-level messages): role "bot"/"user",
    `message`, `secondsFromStart`, and `time`/`endTime` in epoch ms. Vapi has no
    word timings, so each turn gets the start/end of its message. Consecutive
    messages from the same speaker are merged into one turn. System and tool
    messages are skipped.
    """
    art = obj.get("artifact") if isinstance(obj.get("artifact"), dict) else {}
    msgs = art.get("messages") or obj.get("messages") or []
    turns = []
    for m in msgs:
        role = (m.get("role") or "").lower()
        if role in VAPI_AGENT_ROLES:
            role = "agent"
        elif role in VAPI_USER_ROLES:
            role = "user"
        else:
            continue
        text = (m.get("message") or m.get("content") or "").strip()
        if not text:
            continue
        start = m.get("secondsFromStart")
        timed = start is not None
        start = float(start or 0.0)
        if m.get("time") is not None and m.get("endTime") is not None:
            end = start + max(0.0, (float(m["endTime"]) - float(m["time"])) / 1000)
        elif m.get("duration") is not None:
            d = float(m["duration"])
            end = start + (d / 1000 if d > 100 else d)
        else:
            end = start
        if turns and turns[-1].role == role:
            prev = turns[-1]
            prev.text += " " + text
            prev.end = max(prev.end, end)
            continue
        turns.append(Turn(len(turns), role, text, start, end, [], timed=timed))
    if not turns:
        transcript = art.get("transcript") or obj.get("transcript")
        if isinstance(transcript, str):
            return call_from_text(transcript, obj.get("id") or "unknown")
    a, b = _iso_seconds(obj.get("startedAt")), _iso_seconds(obj.get("endedAt"))
    duration = (b - a) if a is not None and b is not None else max((t.end for t in turns), default=0.0)
    meta = {k: obj.get(k) for k in ("assistantId", "endedReason", "type", "status") if obj.get(k)}
    meta["platform"] = "vapi"
    return Call(obj.get("id") or "unknown", turns, duration, meta)


def call_from_any(obj: dict) -> Call:
    return call_from_vapi(obj) if is_vapi(obj) else call_from_retell(obj)


def load_calls(path: str | Path) -> list:
    """A Retell or Vapi call JSON file, a JSON list of calls, a .txt transcript, or a folder of them."""
    p = Path(path)
    files = sorted([*p.glob("*.json"), *p.glob("*.txt")]) if p.is_dir() else [p]
    calls = []
    for f in files:
        if f.suffix.lower() == ".txt":
            calls.append(call_from_text(f.read_text(), f.stem))
            continue
        data = json.loads(f.read_text())
        for obj in data if isinstance(data, list) else [data]:
            calls.append(call_from_any(obj))
    return calls
