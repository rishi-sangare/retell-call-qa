import json
from pathlib import Path

import pytest

from callqa.load import call_from_retell, call_from_text, call_from_vapi, is_vapi, load_calls
from callqa.rubric import check_objections, load_rubric, score_steps
from callqa.score import fleet_summary, score_call
from callqa.timing import timing_findings

ROOT = Path(__file__).parent.parent
RUBRIC = load_rubric(ROOT / "rubric" / "roofing_inbound.json")


def utter(role, text, start, per_word=0.3):
    words, t = [], start
    for w in text.split():
        words.append({"word": w, "start": round(t, 3), "end": round(t + per_word - 0.05, 3)})
        t += per_word
    return {"role": role, "content": text, "words": words}


def call(*utterances):
    return call_from_retell({"call_id": "t", "transcript_object": list(utterances)})


# --- loading -----------------------------------------------------------------

def test_loads_retell_transcript_object():
    c = call(utter("agent", "Hi there", 0.5), utter("user", "Hello", 2.0))
    assert [t.role for t in c.turns] == ["agent", "user"]
    assert c.turns[0].start == 0.5 and c.turns[1].end == pytest.approx(2.25)


def test_turn_without_words_has_no_timing_findings():
    c = call_from_retell({"call_id": "x", "transcript_object": [
        {"role": "user", "content": "hi"}, {"role": "agent", "content": "hello"}]})
    assert timing_findings(c) == []


PLAIN = """Agent: Thanks for calling Ridgeline Roofing, this is Ava. How can I help?
Customer: Hi, how much for a new roof?
the house is pretty big
Agent: Totally fair question. The inspection is free, can we come take a look Thursday morning?
"""


def test_plain_text_transcript():
    c = call_from_text(PLAIN, "t1")
    assert [t.role for t in c.turns] == ["agent", "user", "agent"]
    assert "pretty big" in c.turns[1].text
    [o] = check_objections(c, RUBRIC)
    assert o.handled and timing_findings(c) == []


def test_retell_object_with_only_transcript_string():
    c = call_from_retell({"call_id": "x", "transcript": PLAIN})
    assert len(c.turns) == 3 and c.call_id == "x"


def test_folder_with_txt(tmp_path):
    (tmp_path / "a.txt").write_text(PLAIN)
    [c] = load_calls(tmp_path)
    assert c.call_id == "a" and len(c.turns) == 3


def vapi_msg(role, text, start, end, base=1796400000000):
    return {"role": role, "message": text, "time": base + int(start * 1000),
            "endTime": base + int(end * 1000), "secondsFromStart": start}


def test_vapi_call_object():
    c = call_from_vapi({"id": "v1", "artifact": {"messages": [
        {"role": "system", "message": "You are Ava.", "time": 0, "secondsFromStart": 0},
        vapi_msg("bot", "Thanks for calling Ridgeline Roofing.", 0.5, 2.0),
        vapi_msg("user", "Hi, my roof", 3.0, 3.8),
        vapi_msg("user", "is leaking.", 3.9, 4.6),
        {"role": "tool_calls", "toolCalls": [], "time": 0, "secondsFromStart": 5},
        vapi_msg("bot", "Sorry to hear that.", 9.0, 10.0),
    ]}})
    assert c.call_id == "v1" and [t.role for t in c.turns] == ["agent", "user", "agent"]
    assert c.turns[1].text == "Hi, my roof is leaking." and c.turns[1].end == pytest.approx(4.6)
    assert [f.check for f in timing_findings(c)] == ["dead air"]


def test_vapi_detected_and_falls_back_to_transcript(tmp_path):
    obj = {"id": "v2", "artifact": {"transcript": "AI: Thanks for calling.\nUser: How much is a roof?"}}
    assert is_vapi(obj)
    (tmp_path / "v.json").write_text(json.dumps(obj))
    [c] = load_calls(tmp_path)
    assert [t.role for t in c.turns] == ["agent", "user"]


def test_vapi_sample_matches_retell_version():
    retell = score_call(load_calls(ROOT / "samples" / "calls" / "call_03_talkover_deadair.json")[0], RUBRIC)
    vapi = score_call(load_calls(ROOT / "samples" / "vapi")[0], RUBRIC)
    assert vapi.score == retell.score
    assert {f.check for f in vapi.timing} == {f.check for f in retell.timing}


# --- timing ------------------------------------------------------------------

def gap_call(gap, user_text="My roof is leaking."):
    u = utter("user", user_text, 1.0)
    end = u["words"][-1]["end"]
    return call(utter("agent", "Thanks for calling.", 0.0), u, utter("agent", "Okay.", end + gap))


@pytest.mark.parametrize("gap,expected", [
    (0.6, []),
    (1.8, ["slow reply"]),
    (3.5, ["dead air"]),
    (-0.4, ["talked over caller"]),
])
def test_reply_gap_classification(gap, expected):
    assert [f.check for f in timing_findings(gap_call(gap))] == expected


def test_quick_reply_after_unfinished_sentence_is_a_cut_off():
    found = timing_findings(gap_call(0.1, "I was wondering if you could -"))
    assert [f.check for f in found] == ["cut caller off"]


def test_quick_reply_after_finished_sentence_is_fine():
    assert timing_findings(gap_call(0.1, "My roof is leaking.")) == []


def test_monologue():
    long = " ".join(["word"] * 50) + "."
    found = timing_findings(call(utter("agent", long, 0.0)))
    assert [f.check for f in found] == ["monologue"]


# --- rubric ------------------------------------------------------------------

def test_conditional_step_is_skipped_when_caller_never_mentions_it():
    c = call(utter("agent", "Thanks for calling Ridgeline Roofing. How can I help?", 0),
             utter("user", "I need a new roof.", 4))
    ins = next(s for s in score_steps(c, RUBRIC) if s.step == "insurance")
    assert ins.passed and "not needed" in ins.evidence


def test_conditional_step_required_after_hail():
    c = call(utter("agent", "Thanks for calling Ridgeline Roofing. How can I help?", 0),
             utter("user", "We had hail yesterday.", 4))
    ins = next(s for s in score_steps(c, RUBRIC) if s.step == "insurance")
    assert not ins.passed


def test_greeting_must_be_in_first_agent_turn():
    c = call(utter("agent", "Hello?", 0), utter("user", "Hi.", 1), utter("agent", "Thanks for calling Ridgeline Roofing.", 2))
    g = next(s for s in score_steps(c, RUBRIC) if s.step == "greeting")
    assert not g.passed


@pytest.mark.parametrize("reply,handled,why", [
    ("Totally fair. The inspection is free, can we come take a look Thursday?", True, "acknowledged it and steered"),
    ("I understand.", False, "didn't steer"),
    ("Are you the homeowner?", False, "ignored it"),
])
def test_objection_handling(reply, handled, why):
    c = call(utter("user", "How much for a new roof?", 0), utter("agent", reply, 3))
    [o] = check_objections(c, RUBRIC)
    assert o.kind == "price_only" and o.handled is handled and why in o.why


def test_objection_with_no_reply():
    [o] = check_objections(call(utter("user", "I'll think about it.", 0)), RUBRIC)
    assert not o.handled and "no answer" in o.why


# --- whole calls -------------------------------------------------------------

@pytest.fixture(scope="module")
def samples():
    calls = {c.call_id: c for c in load_calls(ROOT / "samples" / "calls")}
    return {k: score_call(c, RUBRIC) for k, c in calls.items()}


def test_clean_call_scores_full_marks(samples):
    cs = samples["call_01_hail_booked"]
    assert cs.score == 100 and cs.booked and not cs.timing and not cs.worst


def test_ignored_price_objection_is_worst(samples):
    worst = min(samples.values(), key=lambda c: c.score)
    assert worst.call.call_id == "call_02_price_ignored" and not worst.booked


def test_talk_over_and_dead_air_are_found(samples):
    checks = {f.check for f in samples["call_03_talkover_deadair"].timing}
    assert {"talked over caller", "dead air", "cut caller off", "slow reply"} <= checks


def test_spouse_handled_but_call_back_brushoff_not(samples):
    objs = samples["call_04_spouse_objection"].objections
    assert [(o.kind, o.handled) for o in objs] == [("spouse", True), ("not_now", False)]


def test_monologue_found_in_offscript_call(samples):
    assert any(f.check == "monologue" for f in samples["call_05_offscript_monologue"].timing)


def test_fleet_summary(samples):
    s = fleet_summary(list(samples.values()))
    assert s["calls"] == 5 and s["booked"] == 3 and s["top_issues"]
