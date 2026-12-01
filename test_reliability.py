"""Reliability tests for the n8n Lead Intake workflow: idempotent re-delivery,
alert retries, dead-letter, audit trail. Sample data only.
    python -I test_reliability.py http://localhost:5678 r1
"""
import json
import sys
import urllib.error
import urllib.request
import zlib

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:5678"
RUN = sys.argv[2] if len(sys.argv) > 2 else "r1"
PH = str(zlib.crc32(("rel" + RUN).encode()) % 1000000).zfill(6)


def call(path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, headers={"Content-Type": "application/json"}, method="POST" if data else "GET")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


results = []


def check(name, cond, detail=""):
    results.append(bool(cond))
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "  -> " + str(detail)))


def sales_lead(tag, mode="ok", event=None, phone_suffix="1"):
    body = {"name": f"Rita {tag}", "company": f"Studio {tag} {RUN}", "email": f"rita.{tag}.{RUN}@studio.example",
            "phone": f"+44 7709 {PH[:5]}{phone_suffix}", "budget": 2000, "message": "Need online booking this week",
            "testAlertMode": mode}
    if event:
        body["eventId"] = event
    return body


# 1 healthy alert: delivered on first try
s, b = call("/webhook/lead", sales_lead("ok", "ok", phone_suffix="1"))
check("sales alert delivered on first attempt", s == 200 and b.get("alertStatus") == "delivered" and b.get("alertAttempts") == 1, b)

# 2 flaky alert service: first call fails, retry succeeds
s, b = call("/webhook/lead", sales_lead("flaky", "flaky", phone_suffix="2"))
check("flaky alert service: delivered after a retry (2 attempts)", s == 200 and b.get("alertStatus") == "delivered" and b.get("alertAttempts") == 2, b)

# 3 alert service down: lead still saved, alert goes to dead-letter
s, b = call("/webhook/lead", sales_lead("down", "down", phone_suffix="3"))
down_id = b.get("id")
check("alert service down: lead still saved and answered 200", s == 200 and b.get("ok") is True and down_id, b)
check("alert service down: alert moved to dead-letter after 3 tries", b.get("alertStatus") == "dead-letter" and b.get("alertAttempts") == 3, b)

# 4 idempotent re-delivery: same eventId sent twice -> processed once
ev = f"evt-{RUN}-42"
s1, b1 = call("/webhook/lead", sales_lead("idem", "ok", event=ev, phone_suffix="4"))
s2, b2 = call("/webhook/lead", sales_lead("idem", "ok", event=ev, phone_suffix="4"))
check("first delivery processed normally", s1 == 200 and b1.get("replay") is None and b1.get("eventId") == ev, b1)
check("re-delivery with same eventId returns the same result, marked replay", s2 == 200 and b2.get("replay") is True and b2.get("id") == b1.get("id"), b2)
check("re-delivery did not create or merge a record", b2.get("totalLeads") == b1.get("totalLeads") and b2.get("duplicate") == b1.get("duplicate"), (b1.get("totalLeads"), b2.get("totalLeads")))
check("re-delivery did not send a second alert", b2.get("alertAttempts") == b1.get("alertAttempts") == 1, b2)

# 5 non-sales lead: no alert attempted
s, b = call("/webhook/lead", {"name": "Nia Low", "email": f"nia.{RUN}@yahoo.com"})
check("newsletter lead: no alert attempted", b.get("alertStatus") == "not needed" and b.get("alertAttempts") == 0, b)

# 6 audit trail and dead-letter queue are readable
call("/webhook/lead", {"name": "", "email": "bad"})
s, a = call("/webhook/lead-audit")
outcomes = [e.get("outcome") for e in a.get("audit", [])]
check("audit endpoint answers", s == 200 and isinstance(a.get("audit"), list), (s, a))
check("audit records created, replay ignored and rejected events", {"created", "replay ignored", "rejected"} <= set(outcomes), outcomes[-10:])
s, log = call("/webhook/alert-sink-log")
att = log.get("attempts", {})
check("alert service really received 3 calls for the dead-lettered lead", att.get(f"{down_id}:") == 3, att)
check("alert service really received 1 call for the replayed event (no second alert)", att.get(f"{b1.get('id')}:{ev}") == 1, att)
check("dead-letter queue holds the failed alert with its lead id", any(d.get("leadId") == down_id for d in a.get("deadLetter", [])), a.get("deadLetter"))

print(f"\n{sum(results)}/{len(results)} passed")
sys.exit(0 if all(results) else 1)
