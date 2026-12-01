"""End-to-end tests for the n8n Lead Intake workflow.
Run with n8n running locally and the workflow active:
    python -I test_lead_intake.py http://localhost:5678/webhook/lead
Uses only sample (fictional) data.
"""
import json
import sys
import urllib.error
import urllib.request

URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:5678/webhook/lead"
RUN = sys.argv[2] if len(sys.argv) > 2 else "r1"  # makes data unique per run
import zlib
PH = str(zlib.crc32(RUN.encode()) % 1000000).zfill(6)  # run-unique phone digits


def post(body):
    req = urllib.request.Request(URL, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


results = []


def check(name, cond, detail=""):
    results.append((name, bool(cond)))
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "  -> " + str(detail)))


# 1 invalid: missing name and bad email
s, b = post({"name": "", "email": "not-an-email"})
check("rejects missing name and bad email with 422", s == 422 and b.get("ok") is False and len(b.get("errors", [])) == 2, (s, b))

# 2 invalid: short phone only
s, b = post({"name": "Test Person", "email": f"t.{RUN}@example.org", "phone": "123"})
check("rejects too-short phone", s == 422 and "phone is too short" in b.get("errors", []), (s, b))

# 3 new high-fit lead
s, b = post({"name": "Anna Field", "company": f"Field Studio {RUN}", "email": f"anna.{RUN}@fieldstudio.example", "phone": f"+44 7701 {PH}", "budget": 1500, "message": "We need online booking this week"})
check("high-fit lead accepted (200, not duplicate)", s == 200 and b.get("ok") and b.get("duplicate") is False, (s, b))
check("high-fit lead scored 100 and routed to sales", b.get("score") == 100 and b.get("route") == "sales" and b.get("replyWithin") == "2 hours", b)
check("every point explained", len(b.get("reasons", [])) == 5, b.get("reasons"))
check("sales alert and follow-up draft created", b.get("alert") and b.get("followUpDraft", "").startswith("Hi Anna"), b)

# 4 same person, Gmail dots and +tag -> duplicate by email
s, b = post({"name": "Ben Rowe", "email": f"ben.rowe.{RUN}@gmail.com", "message": "hello"})
first_id = b.get("id")
check("gmail lead accepted", s == 200 and b.get("duplicate") is False, (s, b))
s, b = post({"name": "Ben Rowe", "email": f"benrowe{RUN}+work@gmail.com"})
check("gmail dots and +tag detected as duplicate", b.get("duplicate") is True and b.get("matchedOn") == "email" and b.get("id") == first_id, b)

# 5 duplicate by phone (different email)
s, b = post({"name": "Cara Holt", "email": f"cara.{RUN}@holt.example", "phone": f"07702 {PH}"})
cara = b.get("id")
s, b = post({"name": "C. Holt", "email": f"office.{RUN}@holt.example", "phone": f"07702-{PH[:3]}-{PH[3:]}"})
check("duplicate detected by phone after normalising", b.get("duplicate") is True and b.get("matchedOn") == "phone" and b.get("id") == cara, b)

# 6 duplicate by name + company
s, b = post({"name": "Dan Price", "company": f"Price Physio {RUN}", "email": f"dan.{RUN}@pricephysio.example"})
dan = b.get("id")
s, b = post({"name": "dan price", "company": f"price physio {RUN}", "email": f"info.{RUN}@pricephysio.example"})
check("duplicate detected by name + company (case-insensitive)", b.get("duplicate") is True and b.get("matchedOn") == "name+company" and b.get("id") == dan, b)

# 7 low-fit lead -> newsletter, no draft
s, b = post({"name": "Eve Stone", "email": f"eve.{RUN}@yahoo.com"})
check("low-fit lead routed to newsletter with no draft", b.get("route") == "newsletter" and b.get("followUpDraft") is None and b.get("score") == 0, b)

# 8 mid lead -> nurture
s, b = post({"name": "Finn Moss", "company": f"Moss Yoga {RUN}", "email": f"finn.{RUN}@mossyoga.example", "budget": 400})
check("mid lead (score 55) routed to nurture", b.get("score") == 55 and b.get("route") == "nurture" and b.get("replyWithin") == "1 working day", b)

passed = sum(1 for _, ok in results if ok)
print(f"\n{passed}/{len(results)} passed")
sys.exit(0 if passed == len(results) else 1)
