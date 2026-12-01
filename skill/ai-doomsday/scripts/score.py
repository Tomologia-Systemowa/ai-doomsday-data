#!/usr/bin/env python3
"""Computes AI Doomsday points from report.json.

Usage:
  python3 score.py --report report.json --out scored.json \
      [--previous <repo>/data/latest.json]

- Signals missing from report.json are carried over from --previous (short report).
- A signal whose reading (as_of) is older than 90 days becomes skipped and its
  points are redistributed proportionally within its category.
- An unconfirmed (single-source) reading pointing to a higher-risk status adds
  UNCONFIRMED_SHARE of the gap between the confirmed and the unconfirmed status,
  for at most UNCONFIRMED_MAX_DAYS days from its as_of.
- status_since: the date a signal's current status began (kept while the status matches
  --previous, otherwise the report date).
- Correlated moves (report.json "correlated_moves", carried from --previous): within a
  CORRELATION_GROUPS group the highest-scoring member counts in full, the others at
  CORRELATED_SHARE of their rise in the move, while each keeps the status it had in it.
- Calibration review: flagged when the score has been >= REVIEW_SCORE for REVIEW_DAYS
  (from data/history/index.json next to --previous), or a signal has been at
  REVIEW_SHARE or more for REVIEW_DAYS.
- Triggers and a heavy credit event raise the category score to its floor
  (the top-up is stored in "adjustments").
- Outlook: a dated decision ahead (at most OUTLOOK_MAX_DAYS away) moves the signal by
  OUTLOOK_SHARE * probability * (outlook share - share), up or down, until decision_date.
  With an unconfirmed reading too, the larger effect counts, not the sum.
- Beyond red: statuses black/black2/q150/q200 (150%/200%) and stacked_events on event
  signals let a signal, a category and the score exceed their reference maximum; nothing
  is clipped. max_points still sum to 1000.
- Lasting effects ("lasting_events", carried from --previous): each active one keeps its
  signal at least at status_floor, exempt from STALE_DAYS, until report.json
  "lasting_events_ended" closes it with a dated source.
Prints the calculation as a Polish Markdown table to paste into the report.
"""
import argparse
import json
import os
import sys
from datetime import date, timedelta

sys.path.insert(0, __import__("os").path.dirname(__file__))
from config import (BUDGETS, SIGNALS, STATUS_SHARE, STATUS_EMOJI, DEFAULT_RESTRICTED,
                    TRIGGER_FLOOR_SHARE, HEAVY_CREDIT_FLOOR_A, STALE_DAYS,
                    UNCONFIRMED_SHARE, UNCONFIRMED_MAX_DAYS,
                    REVIEW_SCORE, REVIEW_DAYS, REVIEW_SHARE,
                    CORRELATION_GROUPS, CORRELATION_GROUP_NAMES, CORRELATED_SHARE,
                    CORRELATED_WINDOW_DAYS, BEYOND_RED, EVENT_SIGNALS,
                    EVENT_STACK_SHARE, EVENT_STACK_MAX, LASTING_FIELDS,
                    LASTING_ENDED_FIELDS, OUTLOOK_SHARE, OUTLOOK_MAX_DAYS,
                    OUTLOOK_SOURCES, OUTLOOK_SCHEDULED_MAX, OUTLOOK_FIELDS,
                    band_for, near_boundary, CATEGORY_NAMES)

CARRY_FIELDS = ("value", "unit", "as_of", "status", "preliminary", "source", "note",
                "note_en", "expires", "conflict_of_interest", "license_restricted",
                "unconfirmed", "status_since", "status_prev", "stacked_events", "outlook")


def parse_date(s):
    try:
        return date.fromisoformat(str(s)[:10])
    except (TypeError, ValueError):
        return None


def share_of(status):
    return STATUS_SHARE.get(status) or 0.0


def check_lasting(e, today):
    """Validates one lasting event from report.json; exits on the first error."""
    if not isinstance(e, dict):
        sys.exit(f"ERROR: lasting_events item is not an object: {e!r}")
    eid = e.get("id")
    missing = [k for k in LASTING_FIELDS if k not in e]
    if missing:
        sys.exit(f"ERROR: lasting event {eid!r} is missing fields {missing}.")
    empty = [k for k in LASTING_FIELDS if k not in ("ends_when", "ends_when_en") and not e.get(k)]
    if empty:
        sys.exit(f"ERROR: lasting event {eid!r} has empty fields {empty}.")
    if (e["ends_when"] is None) != (e["ends_when_en"] is None):
        sys.exit(f"ERROR: lasting event {eid!r}: ends_when and ends_when_en must both be text "
                 f"or both null (null = irreversible).")
    if e["signal"] not in SIGNALS:
        sys.exit(f"ERROR: lasting event {eid!r}: unknown signal {e['signal']!r}.")
    if e["status_floor"] not in STATUS_SHARE or not share_of(e["status_floor"]):
        sys.exit(f"ERROR: lasting event {eid!r}: status_floor {e['status_floor']!r} must raise risk.")
    d = parse_date(e["date"])
    if d is None or d > today:
        sys.exit(f"ERROR: lasting event {eid!r}: date {e['date']!r} invalid or in the future.")
    if e.get("unconfirmed"):
        sys.exit(f"ERROR: lasting event {eid!r}: an unconfirmed reading never creates a lasting event.")


def merge_lasting(prev_list, rep, today, warnings):
    """Active lasting events after today's additions and endings."""
    active = {e["id"]: e for e in prev_list if isinstance(e, dict) and e.get("id")}
    added = rep.get("lasting_events", []) or []
    ending = rep.get("lasting_events_ended", []) or []
    for e in added:
        check_lasting(e, today)
    clash = {e["id"] for e in added} & {x.get("id") for x in ending if isinstance(x, dict)}
    if clash:
        sys.exit(f"ERROR: lasting events {sorted(clash)} are both added and ended today.")
    for e in added:
        active[e["id"]] = {k: e[k] for k in LASTING_FIELDS}
    ended = []
    for x in ending:
        missing = [k for k in LASTING_ENDED_FIELDS if not (isinstance(x, dict) and x.get(k))]
        if missing:
            sys.exit(f"ERROR: lasting_events_ended item {x!r} is missing {missing}.")
        if parse_date(x["date"]) is None:
            sys.exit(f"ERROR: lasting_events_ended {x['id']!r}: date is not YYYY-MM-DD.")
        if x["id"] not in active:
            sys.exit(f"ERROR: lasting_events_ended: no active lasting event {x['id']!r}.")
        ev = active.pop(x["id"])
        if ev.get("ends_when") is None:
            warnings.append(f"{x['id']}: irreversible lasting effect ended – explain why in note.")
        ended.append(dict(x, signal=ev["signal"], title=ev["title"], title_en=ev["title_en"]))
    return sorted(active.values(), key=lambda e: (e["date"], e["id"])), ended


def apply_lasting_floor(s, events, today, warnings):
    """Raises the signal to the highest status_floor of its active lasting events."""
    if not events:
        return
    top = max(events, key=lambda e: share_of(e["status_floor"]))
    stale = False
    asof = parse_date(s.get("as_of"))
    if s["status"] != "skipped" and asof and (today - asof).days > STALE_DAYS:
        stale = True
        warnings.append(f"{s['id']}: reading from {asof} older than {STALE_DAYS} days – "
                        f"status kept by lasting event {top['id']}.")
    if stale or s["status"] == "skipped" or share_of(s["status"]) < share_of(top["status_floor"]):
        s["status"] = top["status_floor"]
        s["floor_from"] = top["id"]
    s["lasting"] = [e["id"] for e in events]


def apply_stacking(s, n_lasting_red, warnings):
    """Effective stacked_events: as reported, never below (active lasting red events - 1)."""
    st = s.get("stacked_events", 0) or 0
    if not isinstance(st, int) or isinstance(st, bool) or st < 0:
        sys.exit(f"ERROR: {s['id']} stacked_events must be a whole number ≥ 0, got {st!r}.")
    if st and s["id"] not in EVENT_SIGNALS:
        warnings.append(f"{s['id']}: stacked_events ignored – not an event signal {EVENT_SIGNALS}.")
        st = 0
    if s["id"] in EVENT_SIGNALS:
        st = max(st, n_lasting_red - 1)
    if st and share_of(s["status"]) < 1.0:
        warnings.append(f"{s['id']}: stacked_events ignored – status below red.")
        st = 0
    if st:
        s["stacked_events"] = st
    else:
        s.pop("stacked_events", None)


def check_outlook(s, today, warnings):
    """Validates the signal's outlook; drops it when expired or without effect."""
    o = s.get("outlook")
    if not o:
        s.pop("outlook", None)
        return
    sid = s["id"]
    missing = [k for k in OUTLOOK_FIELDS if o.get(k) in (None, "")]
    if missing:
        sys.exit(f"ERROR: {sid} outlook is missing {missing}.")
    o.pop("added_points", None)
    o.pop("superseded", None)
    if o["status"] not in STATUS_SHARE or o["status"] == "skipped" or o["status"] in BEYOND_RED:
        sys.exit(f"ERROR: {sid} outlook.status {o['status']!r} invalid (no skipped, no beyond red).")
    if o["probability_source"] not in OUTLOOK_SOURCES:
        sys.exit(f"ERROR: {sid} outlook.probability_source must be one of {sorted(OUTLOOK_SOURCES)}.")
    p = o["probability"]
    if isinstance(p, bool) or not isinstance(p, (int, float)) or not 0 < p <= 1:
        sys.exit(f"ERROR: {sid} outlook.probability must be a number in (0, 1], got {p!r}.")
    if o["probability_source"] == "scheduled" and p > OUTLOOK_SCHEDULED_MAX:
        warnings.append(f"{sid}: outlook probability {p} capped at {OUTLOOK_SCHEDULED_MAX} "
                        f"(own estimate for a scheduled decision).")
        o["probability"] = OUTLOOK_SCHEDULED_MAX
    d = parse_date(o["decision_date"])
    if d is None:
        sys.exit(f"ERROR: {sid} outlook.decision_date is not YYYY-MM-DD.")
    if (d - today).days > OUTLOOK_MAX_DAYS:
        sys.exit(f"ERROR: {sid} outlook.decision_date {d} is more than {OUTLOOK_MAX_DAYS} days "
                 f"ahead – put it in the calendar instead.")
    if d < today:
        warnings.append(f"{sid}: outlook decided on {d} → expired, dropped; record the outcome "
                        f"as a confirmed reading.")
        s.pop("outlook")
    elif s["status"] == "skipped":
        warnings.append(f"{sid}: outlook ignored – signal has no confirmed status.")
        s.pop("outlook")
    elif o["status"] == s["status"]:
        warnings.append(f"{sid}: outlook status equals the current status → no effect, dropped.")
        s.pop("outlook")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--report", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--previous")
    a = ap.parse_args()

    rep = json.load(open(a.report, encoding="utf-8"))
    today = parse_date(rep.get("date"))
    if not today:
        sys.exit("ERROR: report.json needs a date field (YYYY-MM-DD).")
    if rep.get("report_type") not in ("full", "short"):
        sys.exit("ERROR: report_type must be 'full' or 'short'.")

    prev, prev_moves, prev_lasting = {}, [], []
    if a.previous:
        try:
            prev_doc = json.load(open(a.previous, encoding="utf-8"))
            for s in prev_doc.get("signals", []):
                prev[s["id"]] = s
            prev_moves = prev_doc.get("correlated_moves", []) or []
            prev_lasting = prev_doc.get("lasting_events", []) or []
        except FileNotFoundError:
            print(f"WARNING: {a.previous} not found – scoring without previous state.", file=sys.stderr)

    given = {s["id"]: s for s in rep.get("signals", [])}
    unknown = set(given) - set(SIGNALS)
    if unknown:
        sys.exit(f"ERROR: unknown signals: {sorted(unknown)}")

    warnings, signals = [], []
    lasting, lasting_ended = merge_lasting(prev_lasting, rep, today, warnings)
    lasting_by_sig = {}
    for e in lasting:
        lasting_by_sig.setdefault(e["signal"], []).append(e)
    for x in lasting_ended:
        if x["signal"] not in given:
            sys.exit(f"ERROR: lasting event {x['id']} ended – give {x['signal']} a fresh status "
                     f"in report.json (its carried status may rest on that event).")
    for sid, (name, name_en, base) in SIGNALS.items():
        if sid in given:
            s = dict(given[sid]); s["carried"] = False
            s.pop("correlated", None)
            for k in ("lasting", "floor_from", "stacked_points"):
                s.pop(k, None)
        elif sid in prev:
            s = {k: prev[sid][k] for k in CARRY_FIELDS if k in prev[sid]}
            s["carried"] = True
        else:
            s = {"status": "skipped", "carried": False,
                 "note": "Brak odczytu.", "note_en": "No reading available."}
            if rep["report_type"] == "full":
                warnings.append(f"{sid}: missing from a full report – marked skipped.")
        s.update(id=sid, category=sid[0], name=name, name_en=name_en, base_max=base)
        if s.get("status") not in STATUS_SHARE:
            sys.exit(f"ERROR: {sid} has invalid status {s.get('status')!r}.")
        if "license_restricted" not in s:
            s["license_restricted"] = sid in DEFAULT_RESTRICTED
        s.setdefault("preliminary", False)
        sig_lasting = lasting_by_sig.get(sid, [])
        apply_lasting_floor(s, sig_lasting, today, warnings)
        asof = parse_date(s.get("as_of"))
        if s["status"] != "skipped" and not sig_lasting:
            if asof is None:
                warnings.append(f"{sid}: as_of is not a YYYY-MM-DD date – reading age not checked.")
            elif (today - asof).days > STALE_DAYS:
                s["status"] = "skipped"
                s["note"] = f"Ostatni odczyt z {asof} jest starszy niż {STALE_DAYS} dni – sygnał pominięty."
                s["note_en"] = f"Last reading from {asof} is older than {STALE_DAYS} days – signal skipped."
                warnings.append(f"{sid}: reading from {asof} older than {STALE_DAYS} days → skipped.")
        u = s.get("unconfirmed")
        if u:
            uasof = parse_date(u.get("as_of"))
            if s["status"] == "skipped":
                warnings.append(f"{sid}: unconfirmed reading ignored – signal has no confirmed status.")
                s.pop("unconfirmed")
            elif u.get("status") not in STATUS_SHARE or u["status"] == "skipped":
                sys.exit(f"ERROR: {sid} unconfirmed.status invalid: {u.get('status')!r}.")
            elif u["status"] in BEYOND_RED:
                sys.exit(f"ERROR: {sid} unconfirmed.status {u['status']!r}: beyond-red statuses "
                         f"need a confirmed reading.")
            elif not u.get("source") or uasof is None:
                sys.exit(f"ERROR: {sid} unconfirmed reading needs source and as_of (YYYY-MM-DD).")
            elif (today - uasof).days > UNCONFIRMED_MAX_DAYS:
                warnings.append(f"{sid}: unconfirmed reading from {uasof} older than "
                                f"{UNCONFIRMED_MAX_DAYS} days → expired, dropped.")
                s.pop("unconfirmed")
            elif STATUS_SHARE[u["status"]] <= STATUS_SHARE[s["status"]]:
                warnings.append(f"{sid}: unconfirmed status is not higher-risk than confirmed → ignored.")
                s.pop("unconfirmed")
        check_outlook(s, today, warnings)
        n_lasting_red = sum(1 for e in sig_lasting if share_of(e["status_floor"]) >= 1.0)
        apply_stacking(s, n_lasting_red, warnings)
        p = prev.get(sid)
        since = parse_date(p.get("status_since")) if p else None
        held = [e["date"] for e in sig_lasting if e["status_floor"] == s["status"]]
        if p and p.get("status") == s["status"] and since and since <= today:
            s["status_since"] = since.isoformat()
            s["status_prev"] = p.get("status_prev")
        else:
            s["status_since"] = today.isoformat()
            s["status_prev"] = p.get("status") if p else None
        if held:
            s["status_since"] = min(held)
        signals.append(s)

    # Redistribute skipped signals' points within each category.
    cats = {}
    for c, budget in BUDGETS.items():
        members = [s for s in signals if s["category"] == c]
        active = [s for s in members if s["status"] != "skipped"]
        active_base = sum(s["base_max"] for s in active)
        for s in members:
            if s["status"] == "skipped":
                s["max_points"], s["points"] = 0, 0
            else:
                s["max_points"] = round(s["base_max"] * budget / active_base, 2)
                share = STATUS_SHARE[s["status"]]
                if s.get("stacked_events"):
                    stacked = min(EVENT_STACK_MAX, share + EVENT_STACK_SHARE * s["stacked_events"])
                    s["stacked_points"] = round((stacked - share) * s["max_points"], 2)
                    share = stacked
                u_add = o_add = 0.0
                if s.get("unconfirmed"):
                    u_add = UNCONFIRMED_SHARE * (STATUS_SHARE[s["unconfirmed"]["status"]] - share)
                if s.get("outlook"):
                    o = s["outlook"]
                    o_add = OUTLOOK_SHARE * o["probability"] * (STATUS_SHARE[o["status"]] - share)
                use_outlook = abs(o_add) > abs(u_add)
                if s.get("unconfirmed"):
                    s["unconfirmed"]["added_points"] = 0.0 if use_outlook else round(u_add * s["max_points"], 2)
                    if use_outlook:
                        s["unconfirmed"]["superseded"] = True
                if s.get("outlook"):
                    s["outlook"]["added_points"] = round(o_add * s["max_points"], 2) if use_outlook else 0.0
                    if not use_outlook:
                        s["outlook"]["superseded"] = True
                share += o_add if use_outlook else u_add
                s["points"] = round(share * s["max_points"], 2)
        if not active:
            warnings.append(f"Category {c}: all signals skipped – budget {budget} is lost.")
        cats[c] = {"raw": round(sum(s["points"] for s in members), 2), "budget": budget,
                   "redistributed": len(active) < len(members)}

    # Correlated moves: carried ones first, then new or re-declared ones from report.json.
    sig_by = {s["id"]: s for s in signals}
    moves = {m["group"]: m for m in prev_moves if m.get("group") in CORRELATION_GROUPS}
    for m in rep.get("correlated_moves", []) or []:
        g = m.get("group")
        if g not in CORRELATION_GROUPS:
            sys.exit(f"ERROR: correlated_moves: unknown group {g!r}.")
        if not m.get("reason") or not m.get("reason_en"):
            sys.exit(f"ERROR: correlated_moves {g}: reason and reason_en are required.")
        ids = m.get("signals") or []
        if isinstance(ids, dict):
            ids = list(ids)
        bad = [i for i in ids if i not in CORRELATION_GROUPS[g]]
        if bad:
            sys.exit(f"ERROR: correlated_moves {g}: {bad} not in group {CORRELATION_GROUPS[g]}.")
        old = moves.get(g, {})
        ok = {}
        for i in ids:
            s = sig_by[i]
            before = s.get("status_prev") or "green"
            if STATUS_SHARE.get(before) is None:
                before = "green"
            mine = old.get("signals", {}).get(i)
            if s["status"] == "skipped" or not STATUS_SHARE[s["status"]]:
                warnings.append(f"{i}: no raised status – left out of correlated move {g}.")
            elif mine and mine.get("status") == s["status"]:
                ok[i] = mine                 # already in this move with the same status
            elif STATUS_SHARE[s["status"]] <= STATUS_SHARE[before]:
                warnings.append(f"{i}: status did not rise – left out of correlated move {g}.")
            elif (today - parse_date(s["status_since"])).days > CORRELATED_WINDOW_DAYS:
                warnings.append(f"{i}: status held since {s['status_since']} – not part of a move "
                                f"within {CORRELATED_WINDOW_DAYS} days, left out of {g}.")
            else:
                ok[i] = {"status": s["status"], "from": before}
        moves[g] = {"group": g, "signals": ok, "since": old.get("since") or today.isoformat(),
                    "reason": m["reason"], "reason_en": m["reason_en"]}
    correlated_moves = []
    for g, m in moves.items():
        keep = {i: v for i, v in m.get("signals", {}).items()
                if isinstance(v, dict) and i in sig_by and sig_by[i]["status"] == v.get("status")}
        for i in set(m.get("signals", {})) - set(keep):
            warnings.append(f"{i}: status changed – left correlated move {g}.")
        if len(keep) < 2:
            if m.get("signals"):
                warnings.append(f"Correlated move {g} ended (fewer than 2 members left).")
            continue
        order = CORRELATION_GROUPS[g]
        rise = {i: max(0.0, sig_by[i]["points"]
                       - STATUS_SHARE[keep[i]["from"]] * sig_by[i]["max_points"]) for i in keep}
        ranked = sorted(keep, key=lambda i: (-rise[i], order.index(i)))
        total = 0
        sig_by[ranked[0]]["correlated"] = {"group": g, "discount_points": 0}
        for i in ranked[1:]:
            s = sig_by[i]
            cut = round(rise[i] * (1 - CORRELATED_SHARE), 2)
            s["points"] = round(s["points"] - cut, 2)
            s["correlated"] = {"group": g, "discount_points": cut}
            total += cut
        correlated_moves.append(dict(m, signals=keep, discount_points=round(total, 2)))
    for c in cats:
        cats[c]["raw"] = round(sum(s["points"] for s in signals if s["category"] == c), 2)

    # Floors: triggers and heavy credit event.
    floors = {}
    for t in rep.get("triggers", []):
        c = t.get("category")
        if c not in BUDGETS:
            sys.exit(f"ERROR: trigger {t!r} has no valid category.")
        floors.setdefault(c, []).append((TRIGGER_FLOOR_SHARE * BUDGETS[c], f"wyzwalacz: {t['name']}",
                                         f"trigger: {t.get('name_en', t['name'])}"))
    lasting_heavy = [e["id"] for e in lasting
                     if e["signal"] == "A8" and share_of(e["status_floor"]) >= 1.0]
    heavy = bool(rep.get("heavy_credit_event")) or bool(lasting_heavy)
    if heavy:
        floors.setdefault("A", []).append((HEAVY_CREDIT_FLOOR_A, "ciężkie zdarzenie kredytowe",
                                           "heavy credit event"))
    adjustments = []
    for c, lst in floors.items():
        floor, reason, reason_en = max(lst, key=lambda x: x[0])
        if cats[c]["raw"] < floor:
            add = round(floor - cats[c]["raw"], 2)
            adjustments.append({"category": c, "points": add, "floor": floor,
                                "reason": reason, "reason_en": reason_en})
    for c in cats:
        cats[c]["final"] = round(cats[c]["raw"] + sum(x["points"] for x in adjustments
                                                      if x["category"] == c), 2)

    score = int(round(sum(v["final"] for v in cats.values())))
    band, band_en = band_for(score)
    outlooks = [s for s in signals if s.get("outlook") and not s["outlook"].get("superseded")]
    outlook_total = round(sum(s["outlook"]["added_points"] for s in outlooks), 2)
    overflow = {"categories": [c for c, v in cats.items() if v["final"] > v["budget"]],
                "score": score > 1000}

    # Calibration review.
    high_since = None
    if score >= REVIEW_SCORE:
        high_since = today
        files = []
        if a.previous:
            idx_p = os.path.join(os.path.dirname(a.previous), "history", "index.json")
            try:
                files = json.load(open(idx_p, encoding="utf-8")).get("files", [])
            except (FileNotFoundError, ValueError):
                files = []
        for f in sorted(files, key=lambda f: f.get("date", ""), reverse=True):
            d = parse_date(f.get("date"))
            if d is None or d >= today:
                continue
            if (f.get("score") or 0) < REVIEW_SCORE:
                break
            high_since = d
    long_held = [{"id": s["id"], "status": s["status"], "since": s["status_since"],
                  "days": (today - parse_date(s["status_since"])).days}
                 for s in signals if s["status"] != "skipped"
                 and STATUS_SHARE[s["status"]] >= REVIEW_SHARE
                 and (today - parse_date(s["status_since"])).days >= REVIEW_DAYS]
    high_days = (today - high_since).days if high_since else 0
    review = {"needed": bool(long_held) or high_days >= REVIEW_DAYS,
              "high_score_since": high_since.isoformat() if high_since else None,
              "high_score_days": high_days, "long_held_signals": long_held}

    out = dict(rep)
    out.update(signals=signals, categories={c: v["final"] for c, v in cats.items()},
               category_detail=cats, adjustments=adjustments, score=score, band=band,
               band_en=band_en, near_boundary=near_boundary(score),
               heavy_credit_event=heavy, calibration_review=review,
               correlated_moves=correlated_moves, overflow=overflow,
               outlook_total=outlook_total,
               lasting_events=lasting, lasting_events_ended=lasting_ended,
               skipped_signals=[s["id"] for s in signals if s["status"] == "skipped"],
               warnings=warnings)
    json.dump(out, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    # Calculation table for the (Polish) report.
    print(f"## Wyliczenie – {today}\n")
    print("| Kat. | Sygnały (punkty/maks.) | Korekta | Wynik/budżet |")
    print("|---|---|---|---|")
    for c, v in cats.items():
        parts = ", ".join(
            f"{s['id']} {STATUS_EMOJI[s['status']]}"
            + (f"(→{STATUS_EMOJI[s['unconfirmed']['status']]}?)" if s.get("unconfirmed") else "")
            + (f"(→{STATUS_EMOJI[s['outlook']['status']]} {s['outlook']['probability']:.0%} do "
               f"{s['outlook']['decision_date']})" if s.get("outlook") else "")
            + (f"(+{s['stacked_events']} zdarz.)" if s.get("stacked_events") else "")
            + (" [trwałe]" if s.get("floor_from") or s.get("lasting") else "")
            + f" {s['points']:g}/{s['max_points']:g}"
            + (f" (skorel. −{s['correlated']['discount_points']:g})"
               if s.get("correlated", {}).get("discount_points") else "")
            for s in signals if s["category"] == c)
        adj = sum(x["points"] for x in adjustments if x["category"] == c)
        red = " (redystrybucja)" if v["redistributed"] else ""
        print(f"| {c} {CATEGORY_NAMES[c][0]} | {parts}{red} | {('+' + format(adj, 'g')) if adj else '–'} "
              f"| {v['final']:g}/{v['budget']} |")
    print(f"\n**Wynik: {score}/1000 – {band}**" + (" (na granicy przedziałów)" if out["near_boundary"] else ""))
    top = sorted([s for s in signals if s["points"] > 0], key=lambda s: -s["points"])[:3]
    print("Najwięcej punktów: " + ", ".join(f"{s['id']} ({s['points']:g})" for s in top))
    if outlooks:
        print(f"Prognozy (najbliższe {OUTLOOK_MAX_DAYS} dni): " + ", ".join(
            f"{s['id']} {s['outlook']['added_points']:+g} ({STATUS_EMOJI[s['outlook']['status']]} "
            f"{s['outlook']['probability']:.0%}, {s['outlook']['probability_source']}, "
            f"{s['outlook']['decision_date']})" for s in outlooks)
            + f". Łącznie {outlook_total:+g} pkt.")
    unc = [s for s in signals if s.get("unconfirmed")]
    if unc:
        print("Niepotwierdzone odczyty (jedno źródło, ważne 14 dni): " + ", ".join(
            f"{s['id']} +{s['unconfirmed']['added_points']:g} (wygasa "
            f"{parse_date(s['unconfirmed']['as_of']) + timedelta(days=UNCONFIRMED_MAX_DAYS)})"
            for s in unc))
    for c in overflow["categories"]:
        print(f"PRZEKROCZENIE: kategoria {c} ponad budżet ({cats[c]['final']:g}/{cats[c]['budget']}).")
    if overflow["score"]:
        print(f"PRZEKROCZENIE SKALI: wynik > 1000 ({score}/1000).")
    if lasting:
        print("\nTRWAŁE SKUTKI:")
        for e in lasting:
            end = e["ends_when"] or "nieodwracalny – bez końca"
            print(f"- {e['id']} ({e['signal']}, {STATUS_EMOJI[e['status_floor']]}) od {e['date']} "
                  f"({(today - parse_date(e['date'])).days} dni): {e['title']} Skutek: "
                  f"{e['effect']} Koniec, gdy: {end}")
    for x in lasting_ended:
        print(f"Zakończony trwały skutek: {x['id']} ({x['signal']}) {x['date']} – {x['note']}")
    for m in correlated_moves:
        print(f"Skorelowany ruch – {CORRELATION_GROUP_NAMES[m['group']][0]} "
              f"({', '.join(m['signals'])}) od {m['since']}: {m['reason']} "
              f"Rabat −{m['discount_points']:g} pkt.")
    if review["needed"]:
        msg = []
        if high_days >= REVIEW_DAYS:
            msg.append(f"wynik ≥ {REVIEW_SCORE} od {review['high_score_since']} ({high_days} dni)")
        if long_held:
            msg.append("długo na najwyższym statusie: " + ", ".join(
                f"{x['id']} {STATUS_EMOJI[x['status']]} od {x['since']} ({x['days']} dni)"
                for x in long_held))
        print("PRZEGLĄD KALIBRACJI: " + "; ".join(msg))
    for w in warnings:
        print(f"WARNING: {w}")


if __name__ == "__main__":
    main()
