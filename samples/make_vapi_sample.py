"""Turn one of the Retell sample calls into Vapi's call format, to show the Vapi loader.

    python3 samples/make_vapi_sample.py
"""
import json
from pathlib import Path

HERE = Path(__file__).parent
BASE_MS = 1796400000000  # call start, epoch ms

src = json.loads((HERE / "calls" / "call_03_talkover_deadair.json").read_text())
messages = [{"role": "system", "message": "You are Ava, the receptionist for Ridgeline Roofing.",
             "time": BASE_MS, "secondsFromStart": 0}]
for u in src["transcript_object"]:
    start, end = u["words"][0]["start"], u["words"][-1]["end"]
    messages.append({
        "role": "bot" if u["role"] == "agent" else "user",
        "message": u["content"],
        "time": BASE_MS + round(start * 1000),
        "endTime": BASE_MS + round(end * 1000),
        "secondsFromStart": start,
    })
    if "inspection" in u["content"].lower() and u["role"] == "agent":
        messages.append({"role": "tool_calls", "time": BASE_MS + round(end * 1000) + 5,
                         "secondsFromStart": end, "toolCalls": [{"function": {"name": "check_calendar"}}]})

last_end = messages[-1].get("endTime", BASE_MS)
call = {
    "id": "vapi_call_03_talkover_deadair",
    "type": "inboundPhoneCall",
    "status": "ended",
    "endedReason": "customer-ended-call",
    "startedAt": "2026-12-04T09:20:00.000Z",
    "endedAt": "2026-12-04T09:%02d:%06.3fZ" % (20 + (last_end - BASE_MS) // 60000, ((last_end - BASE_MS) % 60000) / 1000),
    "artifact": {
        "messages": messages,
        "transcript": "\n".join(("AI: " if m["role"] == "bot" else "User: ") + m["message"]
                                for m in messages if m["role"] in ("bot", "user")),
    },
}
out = HERE / "vapi" / "call_03_talkover_deadair.vapi.json"
out.write_text(json.dumps(call, indent=1))
print("wrote", out)
