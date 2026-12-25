"""Command line entry point: process a JSON file of lead messages."""
import argparse
import json
import os

import quotedesk as qd


def process(messages, db_path, rate_card_path, out_dir):
    rate_card = json.load(open(rate_card_path, encoding="utf-8"))
    clf = qd.train()
    conn = qd.connect(db_path)
    os.makedirs(out_dir, exist_ok=True)
    results = []

    for item in messages:
        text = item["message"]
        fields = qd.extract(text)
        intent = qd.resolve(clf, text)
        scored = qd.score_lead(fields, intent)
        action = qd.decide(fields, intent, scored)
        lead_id = qd.save_lead(conn, item["source"], text, fields, intent, scored, action)
        draft = qd.compose(action, dict(fields, intent=intent["intent"], confidence=intent["confidence"]),
                           scored, rate_card)
        qd.save_draft(conn, lead_id, action, draft["body"], draft["status"])
        results.append({"lead_id": lead_id, "source": item["source"], "message": text,
                        "fields": fields, "intent": intent, "score": scored,
                        "action": action, "draft": draft})

    json.dump(results, open(os.path.join(out_dir, "results.json"), "w", encoding="utf-8"),
              indent=2, ensure_ascii=False)

    lines = []
    for r in results:
        lines.append("#%s %s | score %d | %s -> %s" % (
            r["lead_id"], r["source"], r["score"]["score"], r["intent"]["intent"], r["action"]))
        for reason in r["score"]["reasons"]:
            lines.append("    - " + reason)
        lines.append("    draft: " + r["draft"]["body"].replace("\n", " "))
    open(os.path.join(out_dir, "decision_log.txt"), "w", encoding="utf-8").write("\n".join(lines))
    return results


def main():
    ap = argparse.ArgumentParser(description="QuoteDesk follow-up agent")
    ap.add_argument("--inbox", default="samples.json")
    ap.add_argument("--db", default="out/quotedesk.sqlite")
    ap.add_argument("--rate-card", default="rate_card.json")
    ap.add_argument("--out", default="out")
    args = ap.parse_args()
    messages = json.load(open(args.inbox, encoding="utf-8"))
    results = process(messages, args.db, args.rate_card, args.out)
    print("processed %d leads" % len(results))
    for r in results:
        print("#%s %-22s score %3d  %-16s -> %s" % (
            r["lead_id"], r["source"], r["score"]["score"], r["intent"]["intent"], r["action"]))


if __name__ == "__main__":
    main()
