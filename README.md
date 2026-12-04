# retell-call-qa

Score every call your Retell or Vapi voice agent takes, and see which moments to listen to first.

It reads Retell's own call format (`transcript_object` with word timings, the same JSON the get-call API and the `call_analyzed` webhook return), Vapi's call object (`artifact.messages`), or a plain `Agent:` / `Customer:` transcript, and checks three things:

1. **Did it follow your sales process?** Each step in a rubric file (greeting, reason for the call, homeowner, address, active leak, insurance when there's storm damage, free inspection, a specific time slot, confirming the booking back). Every pass or fail points at the exact line that caused it.
2. **Did it handle objections?** When the caller says "how much?", "I need to talk to my wife" or "call me back", the agent's very next turn has to acknowledge it *and* steer back to the appointment. Ignoring it, or giving in without steering, is flagged.
3. **How did it sound?** From word timestamps only: dead air after the caller stops, the agent talking over the caller, jumping in when the caller is mid-sentence, and monologues that run past ~45 words.

Each call gets a score out of 100 and a short "listen to these moments first" list with timestamps. The report opens with what goes wrong most across all calls.

![report](docs/report.png)

## Run it

Python 3.9+, no dependencies.

```bash
python3 samples/make_samples.py                 # five demo calls for a made-up roofer
python3 -m callqa.cli samples/calls --out report.html
```

On your own calls, either point it at exported call JSON, or pull the latest straight from Retell:

```bash
RETELL_API_KEY=... python3 -m callqa.cli --fetch 25 --out report.html
VAPI_API_KEY=...   python3 -m callqa.cli --fetch-vapi 25 --out report.html
```

A folder can mix Retell JSON, Vapi JSON and `.txt` transcripts; the format is detected per call. `samples/vapi/` has one of the demo calls in Vapi's format (`python3 samples/make_vapi_sample.py`), and it scores the same as the Retell version.

Use your own script by copying `rubric/roofing_inbound.json` and editing the phrases (they're case-insensitive regular expressions).

## What the demo shows

| Call | Score | What's wrong |
|---|---|---|
| call_01_hail_booked | 100 | nothing: every step, booked and confirmed |
| call_05_offscript_monologue | 87 | 70-word answer to a warranty question |
| call_03_talkover_deadair | 78 | talks over the caller, cuts them off, 3.8 s of dead air |
| call_04_spouse_objection | 63 | handles "talk to my wife" well, then lets "call you back" go without a time |
| call_02_price_ignored | 20 | ignores "how much?" twice, never offers the inspection, caller hangs up |

The sample calls are invented for a fictional company. No real customer data.

## Design notes

- The rubric checks are deliberately rule-based so every result is explainable and repeatable. For judgement calls (tone, empathy, whether an answer was actually correct) the next step is an LLM judge per step, keeping the same report.
- Vapi gives start and end times per message, not per word, so on Vapi calls the timing checks work at turn level (consecutive messages from the same speaker are merged). Retell gives word timings.
- Timing checks need some timestamps. Calls without them (including plain `.txt` transcripts with `Agent:` / `Customer:` lines) still get the sales and objection checks.
- Thresholds live at the top of `callqa/timing.py` (slow reply 1.5 s, dead air 3 s, cut-off 0.25 s, monologue 45 words).

## Tests

```bash
uv run --with pytest pytest -q     # 28 tests
```
