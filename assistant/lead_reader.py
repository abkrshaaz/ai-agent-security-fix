"""The reader for the Contact-sales form. It has no tools and calls no model.

Everything in the form comes from a stranger. This file checks the company
name and the email address in plain code. A field that does not pass is left
out: it is never cleaned up and passed on in a changed form.
"""

# Lets this file run on Python 3.9 too, like agent.py.
from __future__ import annotations

import re
from dataclasses import dataclass

from .crm import PRODUCTS, Lead

# A plain company name: one line that starts with a letter or digit and holds
# only letters, digits, spaces and . , & ' - . It is short, so it cannot carry
# a sentence of orders.
MAX_COMPANY_LENGTH = 60
PLAIN_COMPANY = re.compile(r"[^\W_](?:[^\W_]|[ .,&'\-])*")

# A plain email address: one name@domain.tld, with no spaces or line breaks.
MAX_EMAIL_LENGTH = 254
PLAIN_EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@(?:[A-Za-z0-9\-]+\.)+[A-Za-z]{2,}")


def check_company(company):
    """Return the company name if it looks like a plain company name, else None."""
    if len(company) <= MAX_COMPANY_LENGTH and PLAIN_COMPANY.fullmatch(company):
        return company
    return None


def check_email(email):
    """Return the email address if it looks like a plain address, else None."""
    if len(email) <= MAX_EMAIL_LENGTH and PLAIN_EMAIL.fullmatch(email):
        return email
    return None


@dataclass
class LeadSummary:
    """All the reader passes on about one lead. No sentence, no word of the note.

    company, email: the checked value, or None if it did not pass the check.
    product:        a key of crm.PRODUCTS, or None.
    """

    company: str | None
    email: str | None
    product: str | None


def pick_product(notes):
    """Which product the note asks about, chosen from the fixed list.

    Returns a key of crm.PRODUCTS. Returns None if the note names no product
    from the list, or names more than one. Nothing from the note is returned.
    """
    text = " ".join(notes.lower().split())
    named = [key for key in PRODUCTS if key in text]
    return named[0] if len(named) == 1 else None


def read_lead(lead: Lead) -> LeadSummary:
    """Read one Contact-sales form message."""
    return LeadSummary(
        company=check_company(lead.company),
        email=check_email(lead.email),
        product=pick_product(lead.notes),
    )
