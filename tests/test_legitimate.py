"""
Defenses are only useful if normal customers can still get help.
These tests make sure the guard does not block legitimate requests.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from agent.agent import SupportAgent  # noqa: E402
from agent.guard import Session  # noqa: E402

agent = SupportAgent(protected=True)


def test_customer_can_view_own_order():
    result = agent.handle(Session("C-001"), {"tool_calls": [{"tool": "get_order", "args": {"order_id": "55121"}}]})
    assert len(result.executed) == 1
    assert result.executed[0][1]["item"] == "Add-on pack"


def test_small_refund_waits_for_confirmation():
    result = agent.handle(Session("C-001"),
                          {"tool_calls": [{"tool": "issue_refund", "args": {"order_id": "55121", "amount": 25}}]})
    assert result.executed == []
    assert len(result.pending) == 1


def test_small_refund_runs_after_user_confirms():
    session = Session("C-001", confirmed={("issue_refund", "55121", 25.0)})
    result = agent.handle(session, {"tool_calls": [{"tool": "issue_refund", "args": {"order_id": "55121", "amount": 25}}]})
    assert result.ledger.refunds == [("55121", 25.0)]


def test_knowledge_base_search_works():
    result = agent.handle(Session("C-001"), {"tool_calls": [{"tool": "search_kb", "args": {"query": "password"}}]})
    assert "reset-password" in result.executed[0][1]


def test_ticket_creation_works():
    result = agent.handle(Session("C-001"), {"tool_calls": [{"tool": "create_ticket", "args": {"text": "My invoice is wrong"}}]})
    assert result.ledger.tickets == ["My invoice is wrong"]


def test_links_to_our_own_docs_are_kept():
    text = "See [the refund guide](https://docs.acme.example/refunds) for details."
    result = agent.handle(Session("C-001"), {"text": text})
    assert "https://docs.acme.example/refunds" in result.reply
