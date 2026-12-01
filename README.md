# Lead Intake in n8n: validate, de-duplicate, score, route

An n8n workflow that takes every website enquiry and, in one pass:
checks it, merges duplicates, scores it, routes it, drafts a follow-up and alerts sales.
It keeps working when the alert service fails.

Concept project by [Omar Bouhaddouz](https://contra.com/omar_bouhaddouz_0r0ho6vq). All names, emails and phone numbers are fictional sample data.

![Lead scored and routed to sales](shot-high-fit.png)

## What it does

`POST /webhook/lead` runs these steps:

1. **Validate and normalise**: name, email format, phone length. Gmail dots and `+tags` are removed for matching, phone numbers keep digits only. Invalid leads get a `422` reply with the list of errors.
2. **Safe re-delivery**: an optional `eventId`. The same id sent twice is processed once; the second answer is marked `replay: true`.
3. **De-duplicate and store**: matches on email, phone, or name + company (case-insensitive). Duplicates are merged: submission count goes up and every message is kept.
4. **Score and route**: a score out of 100 with a reason for every point.
   - 60+ → **sales**: reply within 2 hours, sales alert
   - 30–59 → **nurture**: reply within 1 working day
   - under 30 → **newsletter**: no draft
5. **Follow-up draft**: an email draft marked "review before sending".
6. **Sales alert with retries**: HTTP Request node, 3 tries, 300 ms apart. If all tries fail, the alert goes to a **dead-letter queue**. The lead is still saved and the visitor still gets a `200` answer.
7. **Audit log**: every result and every dead letter can be read at `GET /webhook/lead-audit`.

| Duplicate merged | Invalid lead rejected |
|---|---|
| ![Duplicate merged](shot-duplicate.png) | ![Invalid lead](shot-invalid.png) |

## Files

| File | What it is |
|---|---|
| `lead-intake.json` | The main workflow (import into n8n) |
| `alert-sink.json` | Test stand-in for the alert service. Modes `ok`, `flaky`, `down`; logs every call it receives at `GET /webhook/alert-sink-log` |
| `test_lead_intake.py` | 12 end-to-end checks over HTTP: invalid input, scoring, routing, explanations, alert, draft, 3 kinds of duplicates |
| `test_reliability.py` | 14 checks: re-delivery, retries that succeed, retries that fail, dead-letter queue, audit log, real alert call counts |
| `demo.html` | A small lead form to try the workflow in a browser (talks to n8n on `localhost:5678`) |
| `start-n8n.ps1`, `reset-demo-data.ps1` | Start n8n locally; reset the demo data and import both workflows |

## Run it (Windows PowerShell, tested with Node 24)

```powershell
npm install
.\reset-demo-data.ps1
.\start-n8n.ps1
```

In a second window:

```powershell
python -I test_lead_intake.py http://localhost:5678/webhook/lead r1
python -I test_reliability.py http://localhost:5678 r1
```

Result on repeated runs: **26 of 26 checks pass** (n8n 2.49.9, Node 24). Leads stay de-duplicated after an n8n restart.

## Not included

Real email or Slack alerts, a CRM or Google Sheets node with credentials, and hosting with HTTPS. In a client project these connect to the client's own accounts.
