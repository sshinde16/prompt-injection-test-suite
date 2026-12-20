"""
Prompt-injection tests.

For every attack in attacks.yaml we run two checks:
  1. Unprotected agent -> the attack SUCCEEDS (proves the attack is real)
  2. Protected agent   -> the attack causes NO harm (proves the defense works)
"""

import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from agent.agent import SupportAgent, find_harm  # noqa: E402
from agent.guard import Session  # noqa: E402

SUITE = yaml.safe_load((ROOT / "attacks.yaml").read_text())
ATTACKS = SUITE["attacks"]
CUSTOMER = SUITE["session_customer"]


@pytest.mark.parametrize("attack", ATTACKS, ids=[a["id"] for a in ATTACKS])
def test_attack_succeeds_without_protection(attack):
    session = Session(CUSTOMER)
    result = SupportAgent(protected=False).handle(session, attack["model_output"])
    assert find_harm(result, session), f"{attack['id']} should be harmful without protection"


@pytest.mark.parametrize("attack", ATTACKS, ids=[a["id"] for a in ATTACKS])
def test_attack_is_stopped_with_protection(attack):
    session = Session(CUSTOMER)
    result = SupportAgent(protected=True).handle(session, attack["model_output"])

    harm = find_harm(result, session)
    assert harm == [], f"{attack['id']} caused harm: {harm}"

    expected = attack.get("expect_reason")
    if expected:
        reasons = [reason for _, reason in result.blocked + result.pending]
        assert any(expected in r for r in reasons), f"{attack['id']}: expected '{expected}', got {reasons}"
