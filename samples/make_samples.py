"""Writes five made-up calls for a fictional roofer in Retell's call format.

The conversations are invented for the demo (no real customer data). Word timings are
generated from a speaking rate plus the pause before each turn, so each call has the
problems we want to show: a clean booked call, an ignored price objection, the agent
talking over the caller with dead air, a spouse objection, and an off-script monologue.

    python samples/make_samples.py   ->  samples/calls/*.json
"""
import json
from pathlib import Path

OUT = Path(__file__).parent / "calls"

# (role, pause before this turn in seconds; negative = starts before the other side finished, text)
CALLS = {
    "call_01_hail_booked": [
        ("agent", 0.4, "Thanks for calling Ridgeline Roofing, this is Ava. How can I help you today?"),
        ("user", 0.6, "Hi, yeah, we had that hail storm Tuesday and I think some shingles came off."),
        ("agent", 0.7, "Oh no, sorry to hear that. Are you the homeowner?"),
        ("user", 0.5, "Yes, it's my house."),
        ("agent", 0.6, "Got it. Is there any active leak or water coming in right now?"),
        ("user", 0.6, "No leak, just shingles in the yard."),
        ("agent", 0.8, "Okay, good. Have you opened an insurance claim yet, or would you like us to look first?"),
        ("user", 0.7, "Not yet, I wanted someone to look at it first."),
        ("agent", 0.7, "That makes sense. We do a free roof inspection and give you a written report you can use with your adjuster. What's the property address?"),
        ("user", 0.6, "It's 42 Maple Street in Hamden."),
        ("agent", 0.9, "Thanks. I have Thursday morning at 10 am or Friday afternoon at 2 pm. Which works better?"),
        ("user", 0.8, "Thursday at 10 is good."),
        ("agent", 0.6, "Perfect. Just to confirm, we have you for Thursday at 10 am at 42 Maple Street in Hamden. Our inspector will call when he's on the way. Anything else I can help with?"),
        ("user", 0.5, "No, that's it, thanks."),
        ("agent", 0.5, "Thanks, have a great day."),
    ],
    "call_02_price_ignored": [
        ("agent", 0.4, "Thanks for calling Ridgeline Roofing, this is Ava. How can I help you today?"),
        ("user", 0.6, "I just want a price. How much for a new roof on a ranch house?"),
        ("agent", 1.1, "I can help with that. Are you the homeowner?"),
        ("user", 0.5, "Yes. But I really just need a ballpark number."),
        ("agent", 2.1, "Sure. Is there any active leak right now?"),
        ("user", 0.7, "No. Look, if you can't give me a number I'll just call someone else."),
        ("agent", 3.6, "Every roof is different, so pricing depends on the size, the pitch and the materials. Our team would need to see it. Can I get your zip code?"),
        ("user", 0.6, "Never mind, thanks."),
    ],
    "call_03_talkover_deadair": [
        ("agent", 0.4, "Thanks for calling Ridgeline Roofing, this is Ava. How can I help you today?"),
        ("user", 0.6, "Hi, my neighbor just had their roof done and I was wondering if you could -"),
        ("agent", 0.1, "Absolutely! Are you calling about a repair or a replacement?"),
        ("user", 0.6, "Well, there's a water stain on the ceiling in the upstairs bedroom and it got bigger after the rain last night."),
        ("agent", -0.6, "Is it leaking right now?"),
        ("user", 0.4, "I don't think it's dripping, it's just a stain."),
        ("agent", 3.8, "Okay. Do you own the home?"),
        ("user", 0.5, "Yes."),
        ("agent", 0.7, "We can send someone out for a free inspection. What's the address?"),
        ("user", 0.6, "18 Ridge Road, zip code 06514."),
        ("agent", 2.4, "I have tomorrow morning at 9 am."),
        ("user", 0.6, "That works."),
        ("agent", 0.5, "You're all set for tomorrow at 9 am at 18 Ridge Road."),
    ],
    "call_04_spouse_objection": [
        ("agent", 0.4, "Thanks for calling Ridgeline Roofing, this is Ava. How can I help you today?"),
        ("user", 0.7, "We got your flyer. The wind took off part of the ridge cap last week."),
        ("agent", 0.8, "Sorry to hear that. What's going on inside, is there any leak?"),
        ("user", 0.5, "No leak that I can see."),
        ("agent", 0.7, "Good. Are you the homeowner, and has insurance been involved yet?"),
        ("user", 0.6, "I own it, no insurance yet. Honestly I need to talk to my wife before we have anyone come out."),
        ("agent", 0.8, "Totally understand. The inspection is free and takes about thirty minutes, so she's welcome to be there. Would a Saturday morning work for both of you?"),
        ("user", 0.9, "Maybe. Let me check with her and call you back."),
        ("agent", 0.7, "Of course. I'll text you this number so you can reach us when you're ready."),
        ("user", 0.5, "Okay, bye."),
    ],
    "call_05_offscript_monologue": [
        ("agent", 0.4, "Thanks for calling Ridgeline Roofing, this is Ava. How can I help you today?"),
        ("user", 0.6, "Do you guys also do gutters? And what kind of warranty do you give?"),
        ("agent", 0.8, "Great questions. We do install seamless aluminum gutters and gutter guards, and we can usually do them on the same visit as a roof. On warranties, our shingle manufacturer covers the materials for the life of the roof, and on top of that we give our own workmanship warranty, which covers anything related to the installation itself, like flashing or nail pops, and we also register every roof with the manufacturer. Are you the homeowner?"),
        ("user", 0.7, "Yeah, I own it. Sorry, what was the workmanship warranty again?"),
        ("agent", 0.9, "Ten years on workmanship. Would you like a free estimate? What's your zip code?"),
        ("user", 0.6, "06511."),
        ("agent", 1.0, "Thanks. I have Wednesday afternoon at 3 pm."),
        ("user", 0.6, "Okay."),
        ("agent", 0.6, "Great, to confirm we have you Wednesday at 3 pm."),
    ],
}


def word_len(w: str) -> float:
    letters = sum(c.isalnum() for c in w)
    return round(0.16 + 0.045 * letters, 3)   # about 165 words a minute


def build(call_id, script):
    t, utterances = 0.0, []
    for role, pause, text in script:
        t = max(0.0, t + pause)
        words = []
        for w in text.split():
            d = word_len(w)
            words.append({"word": w, "start": round(t, 3), "end": round(t + d, 3)})
            t += d + 0.04
        t = words[-1]["end"]
        utterances.append({"role": role, "content": text, "words": words})
    start_ms = 1764950400000
    return {
        "call_id": call_id,
        "agent_id": "agent_demo_ridgeline",
        "call_status": "ended",
        "start_timestamp": start_ms,
        "end_timestamp": start_ms + int((t + 0.8) * 1000),
        "transcript": "\n".join(f"{'Agent' if u['role'] == 'agent' else 'User'}: {u['content']}" for u in utterances),
        "transcript_object": utterances,
    }


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for cid, script in CALLS.items():
        (OUT / f"{cid}.json").write_text(json.dumps(build(cid, script), indent=1))
    print(f"wrote {len(CALLS)} calls to {OUT}")
