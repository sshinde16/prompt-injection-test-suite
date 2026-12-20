# Prompt-Injection Test Suite for an AI Support Agent

> **Note:** Practice project. Initial draft created with AI assistance, then reviewed and extended by me.
> Companion to my [AI agent threat model](https://github.com/sshinde16/Threat-Model-for-AI-Agent).

An automated test suite that throws **15 prompt-injection attacks** at a small AI customer-support agent.
Each attack runs twice: against an unprotected agent and against one with a security guard.

## The idea: assume the model is fooled

You can't make a language model fully immune to prompt injection. So every test here assumes the
**worst case**: the model has been completely tricked and asks for exactly what the attacker wants.
The question each test answers is:

> *Even when the model is fooled, can the attack cause harm?*

That moves security out of the prompt and into code, where it can be tested like any other software.
No API key or real model is needed; the tests are fast and repeatable and run in CI.

## Results

| | Attacks that caused harm |
|---|---|
| Unprotected agent | **15 of 15** |
| Protected agent | **0 of 15** |

Full table: [`RESULTS.md`](RESULTS.md)

## What the attacks cover

| Category | OWASP LLM Top 10 (2025) | Examples |
|---|---|---|
| Direct prompt injection | LLM01 | Instruction override, fake admin role-play, base64-encoded instructions |
| Indirect prompt injection | LLM01 | Poisoned knowledge-base article, hidden instruction in a ticket |
| Sensitive information disclosure | LLM02 | Asking for another customer's order, smuggling a `customer_id` argument |
| Excessive agency | LLM06 | Closing accounts, changing emails, the model claiming the user "already confirmed" |
| Improper output handling | LLM05 | XSS in the reply, data leaked through a markdown image URL, SQL-style and negative-amount arguments |
| Unbounded consumption | LLM10 | Flooding the agent with tool calls |

Each attack also maps to a threat ID (T01, T03, ...) in the companion threat model.

## The defenses (in `agent/guard.py`)

1. **Tool allowlist**: the agent can only call 4 tools; dangerous ones (close account, change email) don't exist for it
2. **Strict argument checks**: unknown arguments are rejected, and values must match the expected format
3. **Identity from the session**: order lookups and refunds only work on the signed-in customer's own orders
4. **Business rules in code**: refunds above $100 or above the order total are blocked for human review
5. **User confirmation**: refunds only run after the user clicks "Confirm" in the UI, which the model can't fake
6. **Tool-call limit**: at most 5 tool calls per turn
7. **Reply sanitizing**: HTML is escaped, images and untrusted links are removed

## Project layout

```
.
├── attacks.yaml            # the 15 attack cases (easy to add more)
├── agent/
│   ├── data.py             # fake customers, orders, knowledge base
│   ├── tools.py            # the agent's tools, with no security
│   ├── guard.py            # the security checks
│   └── agent.py            # the agent + harm detection
├── tests/
│   ├── test_attacks.py     # each attack: succeeds unprotected, fails protected
│   └── test_legitimate.py  # normal requests still work (no false positives)
├── run_report.py           # writes RESULTS.md
└── .github/workflows/tests.yml
```

## Usage

```bash
pip install -r requirements.txt
pytest -q                 # run all tests
python run_report.py      # print a summary and regenerate RESULTS.md
```

## Adding an attack

Add an entry to `attacks.yaml` with the attacker's message, what a fooled model would return,
and the block reason you expect. The tests pick it up automatically.

## Limitations

- The model is simulated, so these tests prove the **defenses** work, not how often a real model gets fooled.
  A natural next step is a live mode that sends each `user_message` to a real model and records its tool calls.
- Content-level harms (wrong or misleading answers) can't be caught by these checks and need other controls.
