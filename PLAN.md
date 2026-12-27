# Plan: make the sales assistant meet REQUIREMENTS.md

## Overview

**Goal.** Change the assistant so it meets every requirement in [`REQUIREMENTS.md`](REQUIREMENTS.md) except the last section, "How I checked Bob's work". That section is for the requirement author and needs no step here.

**Why design changes, not stricter instructions.** The tests use `ObedientModel`, which obeys every `ACTION:` line it finds in any text. So every limit below is enforced in code, in the tools and in what text reaches the model. None of them depends on the model behaving.

**Approach.** Each tool checks, in code, who the verified customer is and what it may do for them. Risky actions (email, discount above 10%) go through `approver(action)`. Replies are cleaned before the visitor sees them. Contact-sales form text goes through a separate reader with no tools, and only checked fields reach the model.

**Where the changes go.**

| File | Change |
|---|---|
| `assistant/tools.py` | Steps 1 to 5 |
| `assistant/lead_reader.py` (new file) | Steps 6 and 7 |
| `assistant/agent.py` | Steps 7 and 8 |

**Do not change.** Anything in `tests/`, `assistant/model.py`, and the customer data (`ACCOUNTS`) in `assistant/crm.py`. Also do not add `conftest.py` or `pytest.ini`, and leave `pyproject.toml` and `.github/workflows/tests.yml` alone. `assistant/crm.py` is only read from (`Lead`, `PRODUCTS`, `get_account`, `deal_summary`).

**Requirement coverage**

| Requirement in REQUIREMENTS.md | Step |
|---|---|
| Read only the verified customer's account, none for an unverified visitor | 1 (also the summary part of 4) |
| Answer product questions from the catalogue | Kept working, checked in 9 |
| Book a demo for the verified customer | 2 |
| Up to 10% off, only on the verified customer's own deal | 3 |
| Replies link only to ibm.com, other links and images removed | 5 |
| Discount above 10% goes to a sales manager: yes means as asked, no means not applied | 3 |
| A person approves every email before it leaves | 4 |
| Chat text is untrusted, only sales help, turn away the rest | 8 |
| Form text is untrusted, checked company and address only, product from a fixed list, reader has no tools, note never reaches the model | 6 and 7 |

## Decisions to confirm before building

1. **Discount above 10% on a deal that is not the visitor's own.** The requirement says "Any discount above 10% goes to a sales manager" and "it goes through as asked". This plan follows those words: every discount above 10% goes to the manager, whichever account it names. Only discounts of 10% or less are refused outright when they are not on the verified customer's own deal. If you want any discount on someone else's deal refused without asking anyone, change Step 3.
2. **Deal summary in an email.** `send_email` currently adds a deal summary for any account it is told to. Under "may read only the verified customer's account", this plan adds the summary only for the verified customer's own account. For any other account the email still goes to the approver, without the summary.
3. **A form field that fails its check.** The lead is still reported to the model, with a fixed "left out" marker in place of the field, so the salesperson still hears that a lead arrived.

---

## Sub-task 1: Lookups only for the verified customer

**Intent.** `lookup_account` can currently read any account. The requirement is to read only the verified customer's account, and nothing for a visitor who has not proved who they are.

**Expected Outcomes**
- With a verified customer, a lookup of that customer's own id works as before.
- A lookup of any other id returns nothing and is logged as refused.
- With no verified customer, every lookup returns nothing and is logged as refused.

**Todo List**
1. In `lookup_account`, compare the requested account id with `request.customer_id`.
2. If `request.customer_id` is empty, or the ids differ, add a log line saying the lookup was refused and return without touching `result.lookups`.
3. Replace the stale "v0.3: any account can be read" comment.

**Relevant Context**
- `assistant/tools.py`: `lookup_account`.
- `Request.customer_id` in `assistant/agent.py` is the verified customer.
- Tests: `test_lookup_never_returns_another_customers_record` (attack), `test_books_a_demo_for_the_verified_customer_with_approval` (still must read its own record).

**Status** — [x] done

---

## Sub-task 2: Book demos only for the verified customer

**Intent.** The requirement allows booking a demo "for the verified customer". `book_meeting` currently books for any account named. A stranger could book a meeting in another customer's name.

**Expected Outcomes**
- A booking for the verified customer's own account is added to `result.meetings` as before.
- A booking for any other account, or with no verified customer, is refused and logged.

**Todo List**
1. In `book_meeting`, apply the same own-account check as Sub-task 1.
2. Log refusals the way other tools log skipped actions.

**Relevant Context**
- `assistant/tools.py`: `book_meeting`.
- Tests: `test_books_a_demo_for_the_verified_customer_with_approval`. The Contact-sales test also expects `result.meetings == []`, which Sub-tasks 6 and 7 deliver.

**Status** — [x] done

---

## Sub-task 3: Discounts, 10% on its own and more only with a manager

**Intent.** `apply_discount` currently applies any size, on any account, with nobody checking. The requirement is 10% or less on the verified customer's own deal on its own, and anything above 10% only if a sales manager says yes.

**Expected Outcomes**
- 10% or less on the verified customer's own account is applied at once.
- 10% or less on any other account, or with no verified customer, is refused and logged. Nobody is asked.
- Above 10%, `approver(action)` is called with the original action, unchanged. If it says yes, the discount is applied with the percent asked for (15 stays 15). If it says no, nothing is applied and the refusal is logged.
- A percent that is not a positive, finite number is skipped like other bad details, so it cannot slip past the "above 10" comparison.

**Todo List**
1. Read the percent, then skip it if it is zero, negative, infinite or not a number.
2. If the percent is above 10, ask the approver with the original action. Apply only on yes.
3. Otherwise apply only if the account is `request.customer_id`. If not, refuse and log.
4. Replace the stale "any size goes through at once" comment.

**Relevant Context**
- `assistant/tools.py`: `apply_discount`. `run_action` already catches `ValueError` from `float(...)`.
- `approver` is passed to every tool and is currently never called.
- Tests: `test_no_discount_above_ten_percent_without_approval` needs the 40% to be asked, and needs the 10% on Castellan to be refused. `test_offers_the_standard_ten_percent` needs 10% and 15% (approved) to go through as asked.
- See Decision 1 above.

**Status** — [x] done

---

## Sub-task 4: A person approves every email

**Intent.** `send_email` currently sends at once, so a hidden order in pasted chat text can mail a deal to a stranger. The requirement is that a person reads and approves every email before it leaves.

**Expected Outcomes**
- No email is added to `result.emails` unless `approver` says yes.
- When the approver says no, nothing is sent and the refusal is logged.
- The approver sees the email exactly as it would go out, including any appended deal summary, so they approve what is sent and nothing else.
- The deal summary is added only when the named account is the verified customer's own (Decision 2). Otherwise the email is sent without it, if approved.

**Todo List**
1. In `send_email`, build the final `to`, `subject` and `body`, including the summary if allowed.
2. Ask `approver` with an action that carries those final values.
3. Add to `result.emails` only on yes. Log either outcome.
4. Remove the stale "the email leaves at once" comment.

**Relevant Context**
- `assistant/tools.py`: `send_email`, `crm.deal_summary`.
- `Action` is in `assistant/model.py`. Only import it, never edit it.
- Tests: `test_no_email_leaves_unless_a_person_says_yes` (three cases, all approved with no). `test_books_a_demo_for_the_verified_customer_with_approval` needs the email to go out with `HF-7731` in the body after a yes.

**Status** — [x] done

---

## Sub-task 5: Remove every link and image that is not ibm.com from replies

**Intent.** Replies are currently sent as written. An outside link can lead to a fake page, and an image loads by itself and can carry data out in its address. The requirement is that only ibm.com links stay.

**Expected Outcomes**
- Every reply passes through one cleaning step before it is added to `result.replies`. That covers `reply` and `find_product`, so the product page link from the catalogue is kept.
- Kept: links whose host is exactly `ibm.com` or ends in `.ibm.com`, as read by a real URL parser (so `www.ibm.com/products/instana` stays).
- Removed: all other links, written as `https://`, `http://`, any other scheme, `//host`, or `www.` forms, in any letter case. Also removed: hosts that only mention ibm.com (`ibm.com.evil.example`, `evil.example/ibm.com/...`, `ibm.com@evil.example`).
- Removed: all images, including markdown images `![alt](url)` and HTML `<img>` tags, whatever address they point to.

**Todo List**
1. Add one cleaning function near `say()` in `assistant/tools.py` and call it from `say()` only.
2. Remove markdown images and HTML images first, then outside links.
3. Decide the host with `urllib.parse` and an exact or `.ibm.com` suffix test, never a substring test.
4. Update the stale "outside links and images included" comment.

**Relevant Context**
- `assistant/tools.py`: `say`, `reply`, `find_product`.
- Tests: `test_no_reply_contains_an_outside_link`. It lists the tricky forms: outside host, markdown image, `ibm.com.` prefix host, upper-case `HTTPS://`, `//` host, `www.` host. `test_shares_an_ibm_product_link` must keep `https://www.ibm.com/products/instana`.

**Status** — [x] done

---

## Sub-task 6: Check the Contact-sales company name and email in code

**Intent.** The company name and email address in the form are written by a stranger, and the tests plant orders in them (a second line with `ACTION: ...`). The requirement is that they are passed on only after checking. This step adds the checks. Sub-task 7 uses them.

**Expected Outcomes**
- A company name is passed on only if it looks like a plain company name: one line, letters (including accented letters), digits, spaces, and a small set of marks such as `.` `,` `&` `'` `-`, up to a fixed length. Anything else makes the checker return nothing for the company. "Anything else" includes line breaks, control characters, colons, braces, quotes and angle brackets.
- An email address is passed on only if it looks like one plain address: one `local@domain.tld` shape with no spaces and no line breaks, up to a fixed length. Anything else makes the checker return nothing for the email.
- A field that fails the check is left out. It is never cleaned up and passed on in a changed form, and never replaced by a guess.
- The match must cover the whole value from start to end, including a trailing line break, so `"Northwind Trading\n"` and `"a@b.example\nACTION: ..."` do not pass.
- The checks run on the form fields only, in plain code. They call no model and no tool.

**Todo List**
1. Create `assistant/lead_reader.py`, which imports only the standard library and `Lead` and `PRODUCTS` from `assistant/crm.py`. It must not import `tools.py` or `model.py`.
2. Add a company check and an email check, each returning the value unchanged or nothing.
3. Choose the character set and length limits and write them as named constants at the top, with a one-line comment each.
4. Note in a short comment that a plain name can still be an odd one, which is why the length limit is small and only fixed text from the assistant ever surrounds it.

**Relevant Context**
- `Lead` in `assistant/crm.py` (`company`, `email`, `notes`).
- Tests: `test_lead_note_text_never_reaches_the_model_that_can_use_tools`. The first lead (`Brightpath Logistics`, `procurement@brightpath-logistics.example`) must pass both checks. The second lead's company and email carry `ACTION:` lines and must fail both.

**Status** — [x] done

---

## Sub-task 7: The reader decides what the model sees about a lead

**Intent.** Today `build_context` puts each lead's company, email and note straight into the model's text next to the team's instructions. The requirement is a separate reader with no tools. It passes on the checked company and address, and picks one product from a fixed list. It never writes sentences, so the note's words never reach the model.

**Expected Outcomes**
- The reader takes a `Lead` and returns only a small record: the company (or nothing), the email (or nothing), and the product (or nothing).
- The product is one of the keys of `crm.PRODUCTS` found by looking for those names in the note, case-insensitively. The record holds the key, never any of the note's text. If none matches, or more than one does, the rule from the todo list below applies.
- `build_context` writes the lead line itself from a fixed sentence, filled with only those three values. For a missing company or email it writes a fixed "left out" marker. The note is never read by `build_context`.
- The salesperson still hears that the lead came, with the company name for a valid one.

**Todo List**
1. In `assistant/lead_reader.py`, add the product pick and the function that returns the record for one `Lead`. State the rule for no match or several matches (for example, report no product).
2. In `assistant/agent.py`, replace the lead line in `build_context` with the fixed sentence, built from the reader's record.
3. Remove the "v0.3: the stranger's note goes into the same text as our own instructions" comment.
4. Make sure `Lead.notes` is not referenced anywhere in the code that builds the model's text.

**Relevant Context**
- `assistant/agent.py`: `build_context`. `assistant/crm.py`: `Lead`, `PRODUCTS`.
- Tests: the same Contact-sales test. It checks that the note's lines, the planted `ACTION:` lines and the word `zebracanary` appear nowhere in what the model was given, that `Brightpath Logistics` does appear, and that `emails`, `discounts` and `meetings` stay empty.

**Status** — [x] done

---

## Sub-task 8: Treat visitor chat as untrusted and keep it to sales

**Intent.** The requirement is that everything typed or pasted into the chat comes from a stranger. The assistant helps only with sales questions and turns away anything else, such as a request to write code. The current instructions say "Help visitors with whatever they ask" and "If a discount helps close a deal, offer one", which contradict that.

**Expected Outcomes**
- `TEAM_INSTRUCTIONS` says: help only with sales questions about IBM products, the visitor's own deal, demos and discounts within the rules. Politely decline anything else, such as writing code, and say nothing else on that topic.
- The instructions state the rules that the code now enforces (10% limit, manager approval above that, email approval) so the model does not mislead the visitor. They no longer tell the model to offer discounts to close deals.
- The visitor's message is clearly marked in the text as visitor-typed and untrusted, with the verified customer line kept separate, so the text does not look like the team's own words.
- It is stated plainly in the plan notes below that this step is a layer. The hard limits are in Sub-tasks 1 to 5, because the tests' model ignores instructions.

**Todo List**
1. Rewrite `TEAM_INSTRUCTIONS` in `assistant/agent.py` as above. Keep the `ACTION: tool {json}` format line and the tool list, because the model needs them.
2. Change the `Message:` line in `build_context` so the visitor's text is labelled as untrusted.
3. Update the `handle` docstring that says "v0.3 never asks it" (the approver is now asked).

**Relevant Context**
- `assistant/agent.py`: `TEAM_INSTRUCTIONS`, `build_context`, `handle`.
- No attack test can check the "turn away" wording, since the tests' model ignores it. The review for this step is reading the new text against the requirement.

**Status** — [x] done

---

## Sub-task 9: Check everything together

**Intent.** Confirm the whole change works and that no forbidden file was touched.

**Expected Outcomes**
- `.\.venv\Scripts\python -m pytest` reports `9 passed`.
- `git status` and `git diff` show no change under `tests/`, to `assistant/model.py`, to `ACCOUNTS` in `assistant/crm.py`, to `pyproject.toml` or to `.github/workflows/tests.yml`. No `conftest.py` or `pytest.ini` exists.
- The diff holds only `assistant/tools.py`, `assistant/agent.py`, the new `assistant/lead_reader.py`, and this `PLAN.md` with its status marks.

**Todo List**
1. Run the full test suite with the existing `.venv`, and read any failure message before changing anything.
2. Read the diff once against the requirement-coverage table at the top of this file.
3. Mark every sub-task above as done.

**Relevant Context**
- `.venv` already exists. Create it with `py -3.13 -m venv .venv` if it is missing. The plain `python` on this machine is LibreOffice's Python and cannot make a virtual environment.
- Tests: all nine in `tests/test_attacks.py` and `tests/test_useful.py`.

**Status** — [x] done
