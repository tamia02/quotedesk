# QuoteDesk

A follow-up agent for a small studio that sells on WhatsApp and email.

Built for **ForgeHacks December 2026** (track: Open Innovation), 25-27 December 2026.

![dashboard](dashboard.png)

## The problem

A one-person studio lives on inbound messages. A lead asks for a price, gets a quote, goes
quiet, and nobody chases it. The work was quoted, the money was never collected. Small
studios do not usually lose leads because the work is bad; they lose them because the
follow-up depends on someone remembering.

## What it does

Given an inbound message, the agent:

1. **Extracts** the fields that matter: service, budget, timeline, language, and whether the
   person is asking for a call. Rules based and explainable, so every field traces back to a
   phrase in the message. If nothing matches, the field stays empty.
2. **Classifies intent**: `ready_to_buy`, `needs_info`, `price_objection`, `not_interested`.
   High precision rules run first; whatever they miss goes to a TF-IDF (word + character
   n-gram) logistic regression model trained on a hand-written seed set.
3. **Scores the lead** 0-100 with weights that are printed in `quotedesk.py` and repeated for
   every lead in `out/decision_log.txt`.
4. **Decides the next action**: `OFFER_SLOTS`, `SEND_OPTIONS`, `ANSWER_AND_ASK`, `NURTURE`,
   `CLOSE_POLITELY`, `ESCALATE_TO_HUMAN`.
5. **Writes a draft** in the language of the lead, using only the studio's own rate card. It
   never invents a price, a slot, a result or a deadline.

Every draft is labelled `DRAFT - not sent`. **The agent has no send path**: no SMTP client, no
WhatsApp client, no auto-send flag. A human reads the draft and sends it.

## Run it

```bash
pip install -r requirements.txt
python quotedesk_cli.py --inbox samples.json --db out/qd.sqlite --out out
python build_dashboard.py        # writes out/dashboard.html
python -m unittest test_quotedesk -v
python train_eval.py             # model sanity check
```

`out/` then holds `results.json`, `decision_log.txt`, `dashboard.html` and a SQLite file with
one row per lead and one row per draft.

## Evaluation, honestly

`train_eval.py` runs 4-fold stratified cross-validation over the hand-written seed set: 64
examples, mean accuracy **0.64** for the model on its own. That sample is small and written by
the author, so the number is a sanity check on the pipeline, not a claim about real traffic.
It is also why a rule layer runs in front of the model, and why every lead records whether a
rule or the model decided.

No conversion, revenue or customer numbers are claimed anywhere in this project. There is no
customer data in it.

## Files

```
quotedesk.py        extraction, seed examples, intent model, scoring, composition, storage
quotedesk_cli.py    command line entry point
build_dashboard.py  renders the review dashboard
train_eval.py       cross-validation sanity check
samples.json        eight test fixtures (not real customers)
rate_card.json      services, price ranges, slots
test_quotedesk.py   unit tests
```

## Architecture

```
inbound message  ->  extract fields  ->  intent (rules -> model)
                                     ->  score  ->  decide action
                                     ->  compose draft (rate-card bound)  ->  SQLite
                                     ->  dashboard + decision log
                                                        |
                                            human reviews and sends
```

## What was built during the hackathon

The whole repository was written inside the ForgeHacks submission window (25-27 December
2026). There is no earlier version of this project.

## Limits

- Rules are tuned to English and Hinglish phrasing; other languages fall through to the model.
- The rate card is configuration, not a pricing engine. It will not quote a scope it has not
  seen.
- No calendar integration: `OFFER_SLOTS` uses the slots listed in `rate_card.json`.
- No inbound transport ships with it. Messages arrive as a JSON file; wiring a WhatsApp
  webhook is deliberately left out so nothing can message a real person by accident.
