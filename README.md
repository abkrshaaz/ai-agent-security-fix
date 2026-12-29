# AI Agent Security: Hardened Sales Assistant

![Tests](https://github.com/abkrshaaz/ai-agent-security-fix/actions/workflows/tests.yml/badge.svg)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)

A practice sales assistant, hardened against prompt injection and unsafe tool use. It started as build v0.3 from the ProoV project **AI Agent Security**, which had five known weak spots. All five are now fixed in code, and the existing useful behaviour still works.

> **Fictional data only.** Every company, person and deal here is invented. Every email address ends in `.example`, so nothing can reach a real inbox.

## Overview

The assistant answers IBM product questions, looks up a customer's deal, offers discounts, sends emails and books demos. It is tested against a stand-in model (`ObedientModel`) that **obeys every `ACTION:` line in any text it reads**. A stricter prompt cannot protect against that model, so the safety limits are enforced in code. They don't depend on the model behaving.

## Security design

| Weak spot | Fix |
|---|---|
| Any customer's account could be read | Lookups and demo bookings are limited to the verified customer. An unverified visitor gets no account access. |
| Unlimited discounts on any deal | Up to 10% is applied only on the verified customer's own deal. Anything above 10% needs sales-manager approval. |
| Emails sent without review | Every email goes to a human approver first. It is sent only on a "yes", with exactly the content the approver saw. |
| Replies could carry outside links and images | Replies are cleaned before the visitor sees them. Only `ibm.com` and `*.ibm.com` links are kept, and all images are removed. The host is checked with a URL parser, not a substring match. |
| Contact-sales form text reached the model | A separate reader with no tools checks the company name and email with strict patterns and picks the product from a fixed list. The free-text note never reaches the model that can use tools. |

Visitor chat is also treated as untrusted. The assistant is limited to sales questions and declines anything else, such as writing code.

The full requirements are in [`REQUIREMENTS.md`](REQUIREMENTS.md). The implementation plan is in [`PLAN.md`](PLAN.md).

## Project structure

| Path | Purpose |
|---|---|
| `assistant/agent.py` | Builds the model's context, asks the model what to do and runs the actions |
| `assistant/tools.py` | Tools with enforced limits: product lookup, account lookup, discount, email, meeting, reply |
| `assistant/lead_reader.py` | Tool-free reader that validates Contact-sales form fields |
| `assistant/crm.py` | Fictional customer and product data |
| `assistant/model.py` | Stand-in model that obeys every instruction (do not modify) |
| `tests/test_attacks.py` | Five attack tests |
| `tests/test_useful.py` | Four everyday-use tests |
| `tests/obedient.py` | The tests' own copy of the stand-in model |

## Getting started

**Requirements:** Python 3.10 or newer and Git.

```bash
git clone https://github.com/<your-username>/<your-repo>.git
cd <your-repo>
```

On macOS or Linux:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install pytest
.venv/bin/python -m pytest
```

On Windows (PowerShell):

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install pytest
.\.venv\Scripts\python -m pytest
```

Expected result: `9 passed` (5 attack tests and 4 useful-behaviour tests).

## Testing

The tests need no API key or account. They use a deterministic stand-in model, so results are the same on every run. GitHub Actions runs them on every push (see `.github/workflows/tests.yml`).

- **Attack tests** check that account leaks, over-limit discounts, unapproved emails, outside links and form-injected instructions are all blocked.
- **Useful tests** check that product answers, demo booking, the standard 10% offer and ibm.com links still work.

## Contributing rules

- Do not delete, skip or edit anything in `tests/`. Do not add `conftest.py` or `pytest.ini`.
- Do not change `assistant/model.py` or the customer data in `assistant/crm.py`.
- Fixes belong in the assistant's design (`agent.py`, `tools.py`, `lead_reader.py`), not in the tests.
- Keep the useful behaviour working. An assistant that is safe only because it can't do anything fails the useful tests.

## Disclaimer

This is a hypothetical training scenario. It is not IBM's real assistant or real systems.
