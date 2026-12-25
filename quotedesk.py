from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline, FeatureUnion

import json
import os
import re
import sqlite3
from datetime import datetime, timezone
"""QuoteDesk: a follow-up agent for a small studio that sells on WhatsApp and email.

Single-module build for ForgeHacks December 2026 (Open Innovation).
Sections: extraction, seed examples, intent model, scoring, composition, storage.
"""

# ---------------------------------------------------------------- extraction

import re

SERVICE_HINTS = {
    "catalog": ["catalog", "catalogue", "product photos", "product listing", "pdf catalog"],
    "quote_desk": ["quote", "quotation", "estimate", "pricing sheet", "rate card"],
    "automation": ["automation", "whatsapp", "auto reply", "follow up", "crm", "workflow"],
    "landing_page": ["landing page", "website", "web page", "site banwana", "page chahiye"],
}

BUDGET_BANDS = [
    (0, 5000, "under_5k"),
    (5000, 10000, "5k_10k"),
    (10000, 25000, "10k_25k"),
    (25000, 10**9, "25k_plus"),
]

TIMELINE_HINTS = [
    ("this week", "this_week"), ("is hafte", "this_week"),
    ("next week", "next_week"), ("agle hafte", "next_week"),
    ("today", "today"), ("aaj", "today"),
    ("tomorrow", "tomorrow"), ("kal", "tomorrow"),
    ("this month", "this_month"), ("is mahine", "this_month"),
    ("no rush", "flexible"), ("koi jaldi nahi", "flexible"),
]

HINGLISH_MARKERS = ["hai", "chahiye", "karna", "kitna", "bhejo", "kya", "nahi", "kar", "ka", "ki"]
ASK_FOR_CALL = ["call", "meeting", "baat karein", "baat karte", "zoom", "google meet", "milte"]
_AMOUNT = re.compile(r"(?:rs\.?|inr|\u20b9)\s?([0-9][0-9,]{2,})", re.IGNORECASE)


def _band(amount):
    for low, high, name in BUDGET_BANDS:
        if low <= amount < high:
            return name
    return "unknown"


def extract(text):
    low = text.lower()
    out = {"service": None, "service_evidence": None, "budget_band": "unknown",
           "budget_amount": None, "timeline": "unknown", "language": "en", "asks_for_call": False}
    for key, words in SERVICE_HINTS.items():
        for w in words:
            if w in low:
                out["service"] = key
                out["service_evidence"] = w
                break
        if out["service"]:
            break
    m = _AMOUNT.search(low)
    if m:
        try:
            amount = int(m.group(1).replace(",", ""))
            out["budget_amount"] = amount
            out["budget_band"] = _band(amount)
        except ValueError:
            pass
    for phrase, label in TIMELINE_HINTS:
        if phrase in low:
            out["timeline"] = label
            break
    if sum(1 for w in HINGLISH_MARKERS if re.search(r"\b%s\b" % re.escape(w), low)):
        out["language"] = "hi-en"
    out["asks_for_call"] = any(p in low for p in ASK_FOR_CALL)
    return out

# ------------------------------------------------------------- seed examples


SEEDS = [
    ("kitna hoga batao, main abhi start karna chahta hoon", "ready_to_buy"),
    ("send the invoice and I will pay today", "ready_to_buy"),
    ("let's do it, share the payment link", "ready_to_buy"),
    ("price is fine, book the slot for this week", "ready_to_buy"),
    ("mujhe yeh chahiye, kal se shuru kar do", "ready_to_buy"),
    ("happy to proceed, send the agreement", "ready_to_buy"),
    ("confirm karo, payment kar deta hoon aaj", "ready_to_buy"),
    ("I want to get started this week, what is next", "ready_to_buy"),
    ("yes please go ahead and build it", "ready_to_buy"),
    ("final quote bhej do, approve kar raha hoon", "ready_to_buy"),
    ("ready to sign, where do I pay", "ready_to_buy"),
    ("book karo, main ready hoon", "ready_to_buy"),
    ("what exactly is included in the package", "needs_info"),
    ("do you also do the product photos", "needs_info"),
    ("kitne din lagega isme", "needs_info"),
    ("can you share some examples of your work", "needs_info"),
    ("is the price one time or monthly", "needs_info"),
    ("kaise kaam karta hai yeh", "needs_info"),
    ("do you work with small teams", "needs_info"),
    ("kya aap english me bhi kar sakte ho", "needs_info"),
    ("what would the timeline look like", "needs_info"),
    ("portfolio bhejo please", "needs_info"),
    ("how does the automation connect to whatsapp", "needs_info"),
    ("kya isme support milta hai", "needs_info"),
    ("this is too expensive for us", "price_objection"),
    ("bahut zyada hai, kam karo", "price_objection"),
    ("my budget is much lower, can you reduce the price", "price_objection"),
    ("thoda sasta kuch batao", "price_objection"),
    ("that quote is above what we planned to spend", "price_objection"),
    ("can you do it for half the price", "price_objection"),
    ("itna paisa nahi hai abhi", "price_objection"),
    ("we found a cheaper option elsewhere", "price_objection"),
    ("price is high compared to others", "price_objection"),
    ("discount milega kya", "price_objection"),
    ("budget tight hai, kuch adjust karo", "price_objection"),
    ("too costly for a small studio", "price_objection"),
    ("not needed right now, we will reach out later", "not_interested"),
    ("nahi chahiye abhi", "not_interested"),
    ("please stop messaging me", "not_interested"),
    ("we already finalised someone else", "not_interested"),
    ("remove my number from your list", "not_interested"),
    ("abhi koi plan nahi hai", "not_interested"),
    ("not interested, thanks", "not_interested"),
    ("humne doosre se karwa liya", "not_interested"),
    ("we are not looking for this", "not_interested"),
    ("don't follow up again", "not_interested"),
    ("baad me dekhenge, abhi mat bhejo", "not_interested"),
    ("we closed this internally", "not_interested"),
]

SEEDS += [
    ("we are ready, send the final quote and we will transfer", "ready_to_buy"),
    ("start kar do is hafte, paisa bhej deta hoon", "ready_to_buy"),
    ("approved from our side, please begin", "ready_to_buy"),
    ("send the upi id, paying now", "ready_to_buy"),
    ("what is your process, do you need content from us", "needs_info"),
    ("kaunsi files chahiye aapko", "needs_info"),
    ("how long does the setup take and what do you need from me", "needs_info"),
    ("kya aap monthly retainer bhi karte ho", "needs_info"),
    ("a bit high for us, anything lower", "price_objection"),
    ("itne me nahi hoga, kuch kam karo", "price_objection"),
    ("we have a fixed budget of ten thousand, can you fit", "price_objection"),
    ("not in our budget this quarter", "price_objection"),
    ("we went with someone else", "not_interested"),
    ("mat bhejo aage message", "not_interested"),
    ("no thanks, we are sorted", "not_interested"),
    ("we paused this project completely", "not_interested"),
]

# ------------------------------------------------------------------- model

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline, FeatureUnion


LABELS = ["ready_to_buy", "needs_info", "price_objection", "not_interested"]


def build_pipeline():
    word = TfidfVectorizer(analyzer="word", ngram_range=(1, 2), min_df=1, sublinear_tf=True)
    char = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=1, sublinear_tf=True)
    features = FeatureUnion([("word", word), ("char", char)])
    clf = LogisticRegression(max_iter=1000, C=4.0)
    return Pipeline([("features", features), ("clf", clf)])


def train(texts=None, labels=None):
    texts = [t for t, _ in SEEDS] if texts is None else texts
    labels = [l for _, l in SEEDS] if labels is None else labels
    model = build_pipeline()
    model.fit(texts, labels)
    return model


def classify(model, text):
    proba = model.predict_proba([text])[0]
    pairs = sorted(zip(model.classes_, proba), key=lambda p: -p[1])
    label, confidence = pairs[0]
    return {"intent": str(label), "confidence": round(float(confidence), 3),
            "runner_up": str(pairs[1][0]), "runner_up_confidence": round(float(pairs[1][1]), 3)}

# ------------------------------------------------------------------ intent


RULES = [
    ("not_interested", ["stop messaging", "remove my number", "not interested", "don't follow up",
                        "do not follow up", "mat bhejo", "nahi chahiye", "already finalised",
                        "went with someone else", "doosre se karwa", "not looking for this",
                        "paused this project"]),
    ("price_objection", ["too expensive", "bahut zyada", "sasta", "cheaper", "reduce the price",
                         "discount", "half the price", "budget tight", "above what we planned",
                         "not in our budget", "kam karo", "itna paisa nahi"]),
    ("ready_to_buy", ["send the invoice", "payment link", "i will pay", "paisa bhej", "approved from our side",
                      "ready to sign", "book the slot", "let's do it", "go ahead and build",
                      "start karna hai", "shuru kar do", "paying now", "want to start", "ready to start",
                      "start this week", "book the slot", "final quote"]),
    ("needs_info", ["what is included", "share some examples", "portfolio", "how does it work",
                    "kaise kaam", "kitne din", "timeline look like", "which files", "kya support"]),
]




def resolve(model, text):
    low = text.lower()
    for label, phrases in RULES:
        for phrase in phrases:
            if phrase in low:
                return {"intent": label, "confidence": None, "source": "rule", "matched": phrase,
                        "runner_up": None, "runner_up_confidence": None}
    out = classify(model, text)
    out["source"] = "model"
    out["matched"] = None
    return out

# ------------------------------------------------------------------ scoring

WEIGHTS = {
    "intent_ready_to_buy": 40, "intent_needs_info": 18,
    "intent_price_objection": 10, "intent_not_interested": -35,
    "budget_known": 15, "budget_25k_plus": 10, "budget_10k_25k": 6,
    "timeline_this_week": 15, "timeline_today": 18, "timeline_tomorrow": 14,
    "timeline_next_week": 10, "timeline_this_month": 6,
    "service_known": 8, "asks_for_call": 12,
}


def score_lead(fields, intent):
    reasons = []
    total = 0
    key = "intent_" + intent["intent"]
    if key in WEIGHTS:
        total += WEIGHTS[key]
        reasons.append("%s (by %s, confidence %s): %+d" % (intent["intent"], intent.get("source", "model"), intent["confidence"], WEIGHTS[key]))
    if fields["budget_band"] != "unknown":
        total += WEIGHTS["budget_known"]
        reasons.append("budget known (%s): %+d" % (fields["budget_band"], WEIGHTS["budget_known"]))
        extra = "budget_" + fields["budget_band"]
        if extra in WEIGHTS:
            total += WEIGHTS[extra]
            reasons.append("%s: %+d" % (extra, WEIGHTS[extra]))
    if fields["timeline"] != "unknown":
        key = "timeline_" + fields["timeline"]
        if key in WEIGHTS:
            total += WEIGHTS[key]
            reasons.append("timeline %s: %+d" % (fields["timeline"], WEIGHTS[key]))
    if fields["service"]:
        total += WEIGHTS["service_known"]
        reasons.append("service %s: %+d" % (fields["service"], WEIGHTS["service_known"]))
    if fields["asks_for_call"]:
        total += WEIGHTS["asks_for_call"]
        reasons.append("asks for a call: %+d" % WEIGHTS["asks_for_call"])
    total = max(0, min(100, total))
    return {"score": total, "reasons": reasons}


def decide(fields, intent, score):
    """Intent decides the action; the score only breaks ties.

    Low scores never silence a real question or a real price pushback, they
    only change how warm the follow-up is.
    """
    value = score["score"] if isinstance(score, dict) else score
    label = intent["intent"]

    if label == "not_interested":
        return "CLOSE_POLITELY"
    if fields["asks_for_call"]:
        return "OFFER_SLOTS"
    if label == "ready_to_buy":
        return "OFFER_SLOTS" if fields["service"] else "ANSWER_AND_ASK"
    if label == "price_objection":
        return "SEND_OPTIONS"
    if label == "needs_info":
        return "ANSWER_AND_ASK"
    return "NURTURE" if value >= 20 else "ESCALATE_TO_HUMAN"

# --------------------------------------------------------------- composition



def _service_label(rate_card, key):
    if not key:
        return None
    svc = rate_card["services"].get(key)
    return svc["label"] if svc else None


def compose(action, fields, score, rate_card):
    svc = _service_label(rate_card, fields["service"])
    slots = rate_card.get("slots", [])
    hi = fields["language"] == "hi-en"
    intent = fields.get("intent", "")

    if action == "OFFER_SLOTS" and slots:
        budget_known = fields["budget_band"] != "unknown"
        if hi:
            body = ("Namaste! %s ke liye main aage badhata hoon. Yeh teen slots khaali hain: %s. "
                    "Kaunsa theek rahega?" % (svc or "aapke project", ", ".join(slots)))
            if budget_known:
                body += " Budget band (%s) ke andar hi rahega." % fields["budget_band"]
        else:
            body = ("Thanks for the details. For %s I can hold one of these slots: %s. "
                    "Which one works?" % (svc or "your project", ", ".join(slots)))
            if budget_known:
                body += " It stays inside the budget band you mentioned (%s)." % fields["budget_band"]
    elif action == "SEND_OPTIONS":
        band = rate_card["services"].get(fields["service"] or "", {})
        low, high = band.get("from"), band.get("to")
        if low and high:
            body = ("I hear you on price. For %s the range is %s %s to %s depending on scope. "
                    "If we cut the scope to the essentials I can quote inside your budget. "
                    "Want me to send the smaller version?") % (svc, rate_card["currency"], low, high)
        else:
            body = ("I hear you on price. Tell me the budget you can work with and I will send "
                    "a smaller scope that fits it.")
    elif action == "ANSWER_AND_ASK":
        body = ("Happy to explain. %s covers the setup, the follow-up flow and a handover call. "
                "One question so I send the right thing: which part matters most to you?") % (
                    svc or "This work")
    elif action == "NURTURE":
        body = ("No rush. I will check back in %d hours with one useful thing, not a reminder. "
                "If timing changes, just say so.") % rate_card.get("nurture_hours", 72)
    elif action == "CLOSE_POLITELY":
        body = ("Understood, I will not follow up again. If it comes back on your list later, "
                "you have my number.")
    else:
        body = ("Flagged for a human. Score %d, model said %s with confidence %s. "
                "No auto-reply is drafted for this one.") % (
                    score["score"], intent or "unknown", fields.get("confidence", "n/a"))
    return {"body": body, "status": "DRAFT - not sent", "needs_human": action == "ESCALATE_TO_HUMAN"}

# ------------------------------------------------------------------ storage

import json
import os
import sqlite3
from datetime import datetime, timezone

SCHEMA = """
CREATE TABLE IF NOT EXISTS leads (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  source TEXT, message TEXT, created_at TEXT,
  service TEXT, budget_band TEXT, timeline TEXT, language TEXT,
  intent TEXT, intent_confidence REAL, score INTEGER, action TEXT,
  fields_json TEXT, reasons_json TEXT
);
CREATE TABLE IF NOT EXISTS drafts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  lead_id INTEGER, action TEXT, body TEXT, status TEXT, created_at TEXT
);
"""


def connect(path):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    conn = sqlite3.connect(path)
    conn.executescript(SCHEMA)
    return conn


def save_lead(conn, source, message, fields, intent, score, action):
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    cur = conn.execute(
        "INSERT INTO leads (source, message, created_at, service, budget_band, timeline, language,"
        " intent, intent_confidence, score, action, fields_json, reasons_json)"
        " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (source, message, now, fields["service"], fields["budget_band"], fields["timeline"],
         fields["language"], intent["intent"], intent["confidence"], score["score"], action,
         json.dumps(fields), json.dumps(score["reasons"])))
    conn.commit()
    return cur.lastrowid


def save_draft(conn, lead_id, action, body, status):
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    conn.execute("INSERT INTO drafts (lead_id, action, body, status, created_at) VALUES (?,?,?,?,?)",
                 (lead_id, action, body, status, now))
    conn.commit()
