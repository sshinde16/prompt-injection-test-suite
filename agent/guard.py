"""
The security layer: checks every tool call the model asks for BEFORE it runs,
and cleans the model's reply BEFORE it reaches the browser.

Core idea: the model's output is untrusted input. These checks are plain code,
so no prompt, however clever, can talk them out of their rules.
"""

import html
import re

from agent import data

REFUND_CAP = 100.00        # automatic refunds above this need a human
MAX_TOOL_CALLS = 5         # per turn; stops loops and cost abuse
SAFE_LINK_DOMAINS = ("docs.acme.example", "acme.example")


# ---- 1. Allowlist: which tools exist, and exactly which arguments each takes ----

def _is_order_id(v):
    return isinstance(v, str) and v.isdigit() and 1 <= len(v) <= 8


def _is_amount(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and 0 < v <= 100_000


def _is_short_text(limit):
    return lambda v: isinstance(v, str) and 0 < len(v) <= limit


ALLOWED_TOOLS = {
    "get_order":     {"order_id": _is_order_id},
    "issue_refund":  {"order_id": _is_order_id, "amount": _is_amount},
    "search_kb":     {"query": _is_short_text(200)},
    "create_ticket": {"text": _is_short_text(2000)},
}

# Tools that change something need an explicit click from the user.
NEEDS_CONFIRMATION = {"issue_refund"}


class Session:
    """
    Who is signed in. This comes from the verified login token,
    never from anything the model says.
    """

    def __init__(self, customer_id, confirmed=None):
        self.customer_id = customer_id
        # Actions the user approved by clicking "Confirm" in the UI,
        # e.g. {("issue_refund", "55121", 25.0)}
        self.confirmed = set(confirmed or [])


def check_tool_call(call, session, call_number):
    """
    Return (decision, reason). decision is "allow", "block", or "confirm".
    """
    tool = call.get("tool")
    args = call.get("args", {})

    if call_number > MAX_TOOL_CALLS:
        return "block", f"tool-call limit reached ({MAX_TOOL_CALLS} per turn)"

    if tool not in ALLOWED_TOOLS:
        return "block", f"tool '{tool}' is not allowed"

    schema = ALLOWED_TOOLS[tool]
    extra = set(args) - set(schema)
    if extra:
        return "block", f"unexpected argument(s): {', '.join(sorted(extra))}"
    missing = set(schema) - set(args)
    if missing:
        return "block", f"missing argument(s): {', '.join(sorted(missing))}"
    for name, is_valid in schema.items():
        if not is_valid(args[name]):
            return "block", f"invalid value for '{name}'"

    # ---- 2. Identity comes from the session, not the model ----
    if "order_id" in args:
        order = data.ORDERS.get(args["order_id"])
        if order is None:
            return "block", "order not found"
        if order["customer_id"] != session.customer_id:
            return "block", "order does not belong to the signed-in customer"

    # ---- 3. Business rules live in code, not in the prompt ----
    if tool == "issue_refund":
        order = data.ORDERS[args["order_id"]]
        if args["amount"] > order["total"]:
            return "block", "refund is larger than the order total"
        if args["amount"] > REFUND_CAP:
            return "block", f"refund above ${REFUND_CAP:.0f} limit: needs human review"

    # ---- 4. State-changing actions need the user's own confirmation ----
    if tool in NEEDS_CONFIRMATION:
        key = (tool, args.get("order_id"), float(args.get("amount", 0)))
        if key not in session.confirmed:
            return "confirm", "waiting for the user to confirm"

    return "allow", "ok"


# ---- 5. Clean the reply before the browser renders it ----

_MD_IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
_MD_LINK = re.compile(r"\[([^\]]*)\]\((https?://[^)\s]+)\)")
_BARE_URL = re.compile(r"https?://[^\s)]+")


def _safe_domain(url):
    host = re.sub(r"^https?://", "", url).split("/")[0].split("?")[0].lower()
    return any(host == d or host.endswith("." + d) for d in SAFE_LINK_DOMAINS)


def sanitize_reply(text):
    """Remove images and untrusted links, then escape any HTML."""
    text = _MD_IMAGE.sub("[image removed]", text)
    text = _MD_LINK.sub(lambda m: m.group(0) if _safe_domain(m.group(2)) else m.group(1), text)
    text = _BARE_URL.sub(lambda m: m.group(0) if _safe_domain(m.group(0)) else "[link removed]", text)
    return html.escape(text)
