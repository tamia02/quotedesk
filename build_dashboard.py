"""Render out/results.json into a single self-contained dashboard page."""
import html
import json
import os

ROOT = os.path.dirname(os.path.abspath(__file__))
results = json.load(open(os.path.join(ROOT, "out", "results.json"), encoding="utf-8"))

rows = []
for r in results:
    intent = r["intent"]
    src = intent.get("source") or "model"
    conf = intent.get("confidence")
    conf_txt = "" if conf is None else "%.2f" % conf
    rows.append("""
    <tr>
      <td class="mono">#{lid}</td>
      <td class="msg">{msg}</td>
      <td><span class="pill {cls}">{intent}</span><div class="sub">by {src} {conf}</div></td>
      <td class="score"><b>{score}</b><div class="bar"><i style="width:{score}%"></i></div></td>
      <td class="mono small">{action}</td>
      <td class="draft">{draft}</td>
    </tr>""".format(lid=r["lead_id"], msg=html.escape(r["message"][:120]),
                    cls=intent["intent"].replace("_", "-"), intent=html.escape(intent["intent"]),
                    src=src, conf=conf_txt, score=r["score"]["score"],
                    action=html.escape(r["action"]), draft=html.escape(r["draft"]["body"])))

css = """
 :root { --ink:#12161c; --muted:#68707d; --line:#e4e7ec; --accent:#1f6feb; --bg:#f7f8fa; }
 * { box-sizing:border-box; }
 body { margin:0; font-family:-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif; background:var(--bg); color:var(--ink); }
 header { padding:26px 34px 18px; background:#fff; border-bottom:1px solid var(--line); }
 h1 { margin:0; font-size:24px; letter-spacing:-0.4px; }
 .tag { display:inline-block; margin-top:6px; font-size:13px; color:var(--muted); }
 .stats { display:flex; gap:14px; padding:18px 34px; }
 .stat { background:#fff; border:1px solid var(--line); border-radius:10px; padding:14px 18px; min-width:170px; }
 .stat b { display:block; font-size:22px; }
 .stat span { font-size:12px; color:var(--muted); }
 .wrap { padding:0 34px 34px; }
 table { width:100%; border-collapse:collapse; background:#fff; border:1px solid var(--line); border-radius:10px; overflow:hidden; }
 th { text-align:left; font-size:11px; text-transform:uppercase; letter-spacing:.06em; color:var(--muted); padding:12px 14px; border-bottom:1px solid var(--line); background:#fbfcfd; }
 td { padding:12px 14px; border-bottom:1px solid var(--line); vertical-align:top; font-size:13px; }
 tr:last-child td { border-bottom:none; }
 .mono { font-family:ui-monospace,SFMono-Regular,Menlo,monospace; }
 .small { font-size:11px; }
 .sub { font-size:11px; color:var(--muted); margin-top:4px; }
 .msg { max-width:300px; } .draft { max-width:420px; color:#2b313b; }
 .pill { display:inline-block; padding:3px 9px; border-radius:999px; font-size:11px; font-weight:600; }
 .ready-to-buy { background:#e7f6ec; color:#1a7f37; }
 .needs-info { background:#eaf1fd; color:#1f4fd8; }
 .price-objection { background:#fff4e5; color:#9a5b00; }
 .not-interested { background:#fdecec; color:#a52525; }
 .score b { font-size:15px; }
 .bar { height:5px; background:#eef0f3; border-radius:3px; margin-top:6px; width:70px; }
 .bar i { display:block; height:5px; background:var(--accent); border-radius:3px; }
 .note { margin-top:14px; font-size:12px; color:var(--muted); }
"""

page = ("<!doctype html><html><head><meta charset=\"utf-8\"><title>QuoteDesk</title><style>" + css + "</style></head><body>"
        "<header><h1>QuoteDesk</h1><div class=\"tag\">Follow-up agent for a small studio that sells on WhatsApp and email. "
        "Drafts only, nothing is sent.</div></header>"
        "<div class=\"stats\">"
        "<div class=\"stat\"><b>" + str(len(results)) + "</b><span>messages processed</span></div>"
        "<div class=\"stat\"><b>" + str(len(results)) + "</b><span>drafts created (unreviewed)</span></div>"
        "<div class=\"stat\"><b>0</b><span>messages sent by the agent</span></div>"
        "<div class=\"stat\"><b>off</b><span>auto-send</span></div></div>"
        "<div class=\"wrap\"><table><thead><tr><th>Lead</th><th>Inbound message (test fixture)</th><th>Intent</th>"
        "<th>Score</th><th>Action</th><th>Draft</th></tr></thead><tbody>" + "".join(rows) + "</tbody></table>"
        "<div class=\"note\">Messages shown are test fixtures written for the demo, not real customers. "
        "Intent comes from rules first and the model second; the score weights are printed in quotedesk.py "
        "and repeated per lead in out/decision_log.txt.</div></div></body></html>")

open(os.path.join(ROOT, "out", "dashboard.html"), "w", encoding="utf-8").write(page)
print("wrote out/dashboard.html")
