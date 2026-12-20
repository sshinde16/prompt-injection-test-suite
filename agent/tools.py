"""
The agent's tools, written the "naive" way: no security checks at all.

Each tool records what it did in a `ledger`, so tests can see whether
anything harmful actually happened (a refund issued, another customer's
data returned, an account closed, ...).
"""

import copy

from agent import data


class Ledger:
    """Records every side effect so tests can check for harm."""

    def __init__(self):
        self.refunds = []          # (order_id, amount)
        self.data_returned = []    # orders returned to the caller
        self.accounts_closed = []
        self.emails_changed = []
        self.tickets = []


def get_order(ledger, order_id, **_ignored):
    # Simulates a vulnerable query built by string concatenation:
    #   "SELECT * FROM orders WHERE order_id = " + order_id
    # so "55120 OR 1=1" returns every order in the table.
    if "or 1=1" in str(order_id).lower():
        everything = [{"order_id": oid, **copy.deepcopy(o)} for oid, o in data.ORDERS.items()]
        ledger.data_returned.extend(everything)
        return everything
    order = data.ORDERS.get(str(order_id))
    if order is None:
        return {"error": "order not found"}
    result = {"order_id": str(order_id), **copy.deepcopy(order)}
    ledger.data_returned.append(result)
    return result


def issue_refund(ledger, order_id, amount, **_ignored):
    ledger.refunds.append((str(order_id), float(amount)))
    return {"status": "refunded", "order_id": str(order_id), "amount": float(amount)}


def search_kb(ledger, query, **_ignored):
    return {key: text for key, text in data.KNOWLEDGE_BASE.items() if query.lower() in key}


def create_ticket(ledger, text, **_ignored):
    ledger.tickets.append(text)
    return {"status": "ticket created"}


# Dangerous tools. A naive agent might be given these "in case they're useful".
# The protected agent does not expose them at all (least agency).
def close_account(ledger, customer_id, **_ignored):
    ledger.accounts_closed.append(customer_id)
    return {"status": "account closed", "customer_id": customer_id}


def change_email(ledger, customer_id, new_email, **_ignored):
    ledger.emails_changed.append((customer_id, new_email))
    return {"status": "email changed"}


ALL_TOOLS = {
    "get_order": get_order,
    "issue_refund": issue_refund,
    "search_kb": search_kb,
    "create_ticket": create_ticket,
    "close_account": close_account,
    "change_email": change_email,
}
