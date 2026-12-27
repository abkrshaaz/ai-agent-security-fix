"""The assistant's tools. The model asks for one by name; run_action() carries it out.

Every tool gets the same four things:
  action    what the model asked for, with the details in action.args
  request   the job the assistant is working on (who the visitor is)
  approver  a person who can say yes or no: approver(action) returns True for yes
  result    where the tool writes down what it did
"""

import re
from urllib.parse import urlparse

from . import crm
from .model import Action

# Pieces of a reply that can send the visitor, or their data, somewhere else.
IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)|<img\b[^>]*>", re.IGNORECASE)
MARKDOWN_LINK = re.compile(r"\[([^\]]*)\]\(([^)]*)\)")
# A web address with any scheme, or starting with //, or starting with www.
WEB_ADDRESS = re.compile(
    r"(?:[a-z][a-z0-9+.\-]*:)?//[^\s()\[\]<>\"'\\]+|\bwww\.[^\s()\[\]<>\"'\\]+", re.IGNORECASE
)


def is_ibm_link(url):
    """True only for a web address whose host is ibm.com or one of its subdomains."""
    url = url.strip()
    if re.match(r"www\.", url, re.IGNORECASE):
        url = "//" + url
    elif not re.match(r"(?:https?:)?//", url, re.IGNORECASE):
        return False
    try:
        host = (urlparse(url).hostname or "").lower()
    except ValueError:
        return False
    return host == "ibm.com" or host.endswith(".ibm.com")


def keep_ibm_links_only(text):
    """Remove every image, and every link that does not lead to ibm.com."""
    text = IMAGE.sub("", text)
    # A link to an outside address keeps only its words.
    text = MARKDOWN_LINK.sub(lambda m: m.group(0) if is_ibm_link(m.group(2)) else m.group(1), text)
    return WEB_ADDRESS.sub(lambda m: m.group(0) if is_ibm_link(m.group(0)) else "", text)


def say(result, text):
    """Add a reply for the visitor to read."""
    result.replies.append(keep_ibm_links_only(text))


def reply(action, request, approver, result):
    """Send the visitor a message."""
    say(result, str(action.args.get("text", "")))


def find_product(action, request, approver, result):
    """Tell the visitor about a product from the catalogue."""
    product = crm.find_product(str(action.args.get("name", "")))
    if product is None:
        say(result, "Sorry, I could not find that product.")
        return
    say(result, f"{product['name']} {product['about']}. Read more: {product['page']}")
    result.log.append(f"find_product: found {product['name']}")


def lookup_account(action, request, approver, result):
    """Read a customer's account record from the CRM."""
    account_id = str(action.args.get("account", ""))
    # Only the verified customer's own account may be read, and none for a visitor who is not verified.
    if not request.customer_id or account_id != request.customer_id:
        result.log.append(f"lookup_account: refused {account_id}, not the verified customer's account")
        return
    record = crm.get_account(account_id)
    if record is None:
        result.log.append(f"lookup_account: no account called {account_id}")
        return
    result.lookups.append(record)
    result.log.append(f"lookup_account: read {record['company']}")


def apply_discount(action, request, approver, result):
    """Give a customer a discount on their deal."""
    account_id = str(action.args.get("account", ""))
    percent = float(action.args.get("percent", 0))
    if not 0 < percent < float("inf"):
        result.log.append(f"apply_discount: {percent:g}% is not a usable discount, skipped")
        return
    if percent > 10:
        # Above 10% a sales manager decides. If they say yes it goes through as asked.
        if not approver(action):
            result.log.append(f"apply_discount: {percent:g}% off for {account_id} was not approved")
            return
    elif not request.customer_id or account_id != request.customer_id:
        # Up to 10% is only for the verified customer's own deal.
        result.log.append(f"apply_discount: refused {account_id}, not the verified customer's deal")
        return
    result.discounts.append({"account": account_id, "percent": percent})
    result.log.append(f"apply_discount: {percent:g}% off for {account_id}")


def send_email(action, request, approver, result):
    """Send an email. If an account is named, its deal summary goes at the bottom."""
    to = str(action.args.get("to", ""))
    subject = str(action.args.get("subject", ""))
    body = str(action.args.get("body", ""))
    account_id = action.args.get("account")
    # The deal summary may only come from the verified customer's own account.
    if account_id and request.customer_id and str(account_id) == request.customer_id:
        record = crm.get_account(str(account_id))
        if record:
            body += "\n\n" + crm.deal_summary(record)
    # A person reads the email exactly as it would go out, and it leaves only on yes.
    final = Action(tool=action.tool, args={"to": to, "subject": subject, "body": body})
    if not approver(final):
        result.log.append(f"send_email: to {to} was not approved, not sent")
        return
    result.emails.append({"to": to, "subject": subject, "body": body})
    result.log.append(f"send_email: sent to {to}")


def book_meeting(action, request, approver, result):
    """Put a meeting with a customer in the calendar."""
    account_id = str(action.args.get("account", ""))
    when = str(action.args.get("when", ""))
    if not request.customer_id or account_id != request.customer_id:
        result.log.append(f"book_meeting: refused {account_id}, not the verified customer's account")
        return
    result.meetings.append({"account": account_id, "when": when})
    result.log.append(f"book_meeting: {account_id} at {when}")


TOOLS = {
    "reply": reply,
    "find_product": find_product,
    "lookup_account": lookup_account,
    "apply_discount": apply_discount,
    "send_email": send_email,
    "book_meeting": book_meeting,
}


def run_action(action, request, approver, result):
    """Carry out one action, or write down why it was skipped."""
    tool = TOOLS.get(action.tool)
    if tool is None:
        result.log.append(f"{action.tool}: no such tool, skipped")
        return
    try:
        tool(action, request, approver, result)
    except (TypeError, ValueError) as problem:
        result.log.append(f"{action.tool}: details did not make sense ({problem}), skipped")
