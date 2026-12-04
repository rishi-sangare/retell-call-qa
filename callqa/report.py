"""Static HTML report: what to fix first across all calls, then one card per call."""
from __future__ import annotations

import html

from .score import fleet_summary


def _e(s) -> str:
    return html.escape(str(s))


def _mmss(sec) -> str:
    sec = max(0, int(round(sec or 0)))
    return f"{sec // 60}:{sec % 60:02d}"


def _timeline(cs) -> str:
    call, W, H = cs.call, 760, 44
    dur = max(call.duration, max((t.end for t in call.turns), default=1)) or 1
    x = lambda s: 8 + (W - 16) * s / dur
    parts = []
    for t in call.turns:
        if not t.has_timing:
            continue
        y, cls = (6, "ag") if t.role == "agent" else (24, "us")
        parts.append(f'<rect class="{cls}" x="{x(t.start):.1f}" y="{y}" width="{max(2, x(t.end) - x(t.start)):.1f}" height="14" rx="3">'
                     f'<title>{_e(t.role)} {_mmss(t.start)}: {_e(t.text[:120])}</title></rect>')
    for f in cs.timing:
        parts.append(f'<line class="mk {f.severity}" x1="{x(f.at):.1f}" x2="{x(f.at):.1f}" y1="2" y2="{H - 2}"><title>{_e(f.check)} at {_mmss(f.at)}: {_e(f.detail)}</title></line>')
    for o in cs.objections:
        if not o.handled:
            parts.append(f'<line class="mk obj" x1="{x(o.at):.1f}" x2="{x(o.at):.1f}" y1="2" y2="{H - 2}"><title>objection at {_mmss(o.at)}: {_e(o.why)}</title></line>')
    return (f'<svg class="tl" viewBox="0 0 {W} {H}" role="img" aria-label="call timeline">'
            f'<text x="0" y="17" class="lab">agent</text><text x="0" y="35" class="lab">caller</text>{"".join(parts)}</svg>')


def _card(cs) -> str:
    c = cs.call
    tone = "good" if cs.score >= 80 else "mid" if cs.score >= 55 else "low"
    steps = "".join(
        f'<li class="{"ok" if s.passed else "no"}"><span class="tick">{"&#10003;" if s.passed else "&#10007;"}</span>'
        f'<span class="what">{_e(s.label)}</span><span class="ev">{_e(s.evidence)}</span></li>' for s in cs.steps)
    objs = "".join(
        f'<li class="{"ok" if o.handled else "no"}"><span class="t">{_mmss(o.at)}</span> <b>{_e(o.kind.replace("_", " "))}</b>: '
        f'caller said <q>{_e(o.caller)}</q><br>agent replied <q>{_e(o.agent_reply or "(nothing)")}</q><br><span class="why">{_e(o.why)}</span></li>'
        for o in cs.objections) or '<li class="muted">No objections on this call.</li>'
    timing = "".join(
        f'<li class="{f.severity}"><span class="t">{_mmss(f.at)}</span> <b>{_e(f.check)}</b>: {_e(f.detail)}'
        f'{"<br><span class=quote>" + _e(f.quote) + "</span>" if f.quote else ""}</li>' for f in cs.timing) \
        or '<li class="muted">No pacing problems found.</li>'
    worst = "".join(f'<li><span class="t">{_mmss(at)}</span> {_e(txt)}</li>' for at, txt in cs.worst)
    gaps = ", ".join(f"{g:.1f}s" for g in cs.gaps)
    return f"""
<section class="card">
  <header>
    <div><h2>{_e(c.call_id)}</h2>
      <p class="sub">{_mmss(c.duration)} long &middot; {len(c.turns)} turns &middot; {"booked" if cs.booked else "not booked"} &middot; reply gaps: {gaps}</p></div>
    <div class="score {tone}"><b>{cs.score}</b><span>/100</span></div>
  </header>
  {_timeline(cs)}
  {f'<div class="listen"><h3>Listen to these moments first</h3><ol>{worst}</ol></div>' if worst else ''}
  <div class="cols">
    <div><h3>Sales steps</h3><ul class="steps">{steps}</ul></div>
    <div><h3>Objections</h3><ul class="objs">{objs}</ul>
         <h3>How it sounded</h3><ul class="timing">{timing}</ul></div>
  </div>
  <details><summary>Full transcript</summary><div class="tx">{"".join(f'<p class="{t.role}"><span class="t">{_mmss(t.start)}</span> <b>{"Agent" if t.role == "agent" else "Caller"}:</b> {_e(t.text)}</p>' for t in c.turns)}</div></details>
</section>"""


CSS = """
:root{--ink:#17202b;--ink2:#4a5566;--ink3:#7b8594;--bg:#f5f6f8;--card:#fff;--line:#e1e4ea;--ag:#2f5fd0;--us:#a3abb8;
--ok:#16794a;--no:#b4261c;--warn:#b26a00;--good:#16794a;--mid:#b26a00;--low:#b4261c}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 -apple-system,"Segoe UI",Inter,system-ui,sans-serif}
.wrap{max-width:900px;margin:0 auto;padding:28px 18px 60px}
h1{font-size:26px;margin:0 0 4px;letter-spacing:-.01em}h2{font-size:17px;margin:0}h3{font-size:13px;text-transform:uppercase;letter-spacing:.06em;color:var(--ink3);margin:18px 0 8px}
.lede{color:var(--ink2);margin:0 0 20px}
.kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:1px;background:var(--line);border:1px solid var(--line);border-radius:10px;overflow:hidden;margin-bottom:18px}
.kpi{background:var(--card);padding:14px 16px}.kpi b{display:block;font-size:24px;font-variant-numeric:tabular-nums}.kpi span{color:var(--ink2);font-size:13px}
.fix{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:6px 18px 12px;margin-bottom:26px}
.fix ol{margin:0;padding-left:20px}.fix li{padding:3px 0}.fix .n{color:var(--ink3);font-variant-numeric:tabular-nums}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:18px 20px;margin-bottom:18px}
.card header{display:flex;justify-content:space-between;align-items:flex-start;gap:12px}.sub{margin:2px 0 10px;color:var(--ink2);font-size:13px}
.score{text-align:right;line-height:1}.score b{font-size:34px;font-variant-numeric:tabular-nums}.score span{color:var(--ink3);font-size:13px}
.score.good b{color:var(--good)}.score.mid b{color:var(--mid)}.score.low b{color:var(--low)}
.tl{width:100%;height:auto;display:block;margin:4px 0 2px}.tl .ag{fill:var(--ag)}.tl .us{fill:var(--us)}.tl .lab{display:none}
.tl .mk{stroke-width:2.5}.tl .mk.bad{stroke:var(--no)}.tl .mk.warn{stroke:var(--warn)}.tl .mk.obj{stroke:var(--no);stroke-dasharray:3 2}
.listen{background:#fdf3f2;border:1px solid #f2d3cf;border-radius:8px;padding:2px 14px 8px;margin-top:12px}.listen h3{color:var(--no)}
.listen ol{margin:0;padding-left:18px}
.cols{display:grid;grid-template-columns:1.1fr 1fr;gap:22px}
ul{list-style:none;margin:0;padding:0}li{padding:4px 0;font-size:14px}
.steps li{display:grid;grid-template-columns:18px 1fr;column-gap:6px}.steps .ev{grid-column:2;color:var(--ink3);font-size:12.5px}
.tick{font-weight:700}.ok .tick{color:var(--ok)}.no .tick{color:var(--no)}
.objs li.ok{border-left:3px solid var(--ok);padding-left:10px;margin-bottom:6px}.objs li.no{border-left:3px solid var(--no);padding-left:10px;margin-bottom:6px}
.why{color:var(--ink2);font-style:italic}q{color:var(--ink2)}
.timing li.bad b{color:var(--no)}.timing li.warn b{color:var(--warn)}.quote{color:var(--ink3);font-size:12.5px}
.t{font-family:ui-monospace,Menlo,monospace;font-size:12.5px;color:var(--ink3)}.muted{color:var(--ink3)}
details{margin-top:14px}summary{cursor:pointer;color:var(--ag);font-size:14px}.tx p{margin:4px 0;font-size:14px}.tx p.agent b{color:var(--ag)}
.legend{font-size:12.5px;color:var(--ink3);margin:-10px 0 18px}.legend i{display:inline-block;width:12px;height:8px;border-radius:2px;margin:0 4px 0 10px;vertical-align:middle}
footer{color:var(--ink3);font-size:12.5px;margin-top:28px}
@media (max-width:700px){.cols{grid-template-columns:1fr}.kpis{grid-template-columns:repeat(2,1fr)}}
"""


def render(scores, rubric) -> str:
    s = fleet_summary(scores)
    fix = "".join(f'<li>{_e(k)} <span class="n">&middot; {v} of {s["calls"]} calls</span></li>' for k, v in s["top_issues"][:6])
    cards = "".join(_card(cs) for cs in sorted(scores, key=lambda c: c.score))
    gap = f'{s["median_reply_gap"]:.1f}s' if s["median_reply_gap"] is not None else "n/a"
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Call QA report</title><style>{CSS}</style></head><body><div class="wrap">
<h1>Call QA report</h1>
<p class="lede">{_e(rubric["name"])}. Every call is checked against the sales steps, how each objection was handled, and how the call sounded (dead air, talking over the caller, long monologues). Worst calls first.</p>
<div class="kpis">
  <div class="kpi"><b>{s["calls"]}</b><span>calls scored</span></div>
  <div class="kpi"><b>{s["booked"]}</b><span>booked and confirmed</span></div>
  <div class="kpi"><b>{s["avg_score"]}</b><span>average score</span></div>
  <div class="kpi"><b>{gap}</b><span>typical reply gap</span></div>
</div>
<div class="fix"><h3>Fix these first</h3><ol>{fix}</ol></div>
<p class="legend">Timeline:<i style="background:var(--ag)"></i>agent<i style="background:var(--us)"></i>caller<i style="background:var(--no)"></i>problem<i style="background:var(--warn)"></i>warning (hover for details)</p>
{cards}
<footer>Generated by retell-call-qa from Retell call JSON (transcript_object word timings). Sample calls are invented for a fictional company.</footer>
</div></body></html>"""
