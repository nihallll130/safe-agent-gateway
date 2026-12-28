# Safe Agent Gateway

A security guard for AI agents. An agent can't use a tool directly. It asks the
gateway, and the gateway **allows** the action, **asks a human**, or **blocks** it.

```
Agent  →  Gateway checks the action  →  allow      →  the tool runs
                                     →  ask_human  →  waits for Approve or Reject
                                     →  block      →  nothing runs
```

The tools are practice tools. No real email is sent and no real money moves.

## Run it

You need Python 3.10 or newer and Node.js 20.9 or newer.

```bash
./setup.sh    # once: installs everything and creates your secret keys
./start.sh    # starts the gateway and the approval page
./demo.sh     # in a second terminal: a pretend agent asks for 7 actions
```

Open http://localhost:3000 and paste the reviewer key that `start.sh` prints.

Run the tests with `.venv/bin/python -m pytest`.

## What Level 1 does

| Feature | How it works | File |
|---|---|---|
| Three decisions | `decide()` returns allow, ask_human or block, with a reason | `gateway/rules.py` |
| Tool permission | a tool that isn't in `APPROVED_TOOLS` is blocked | `gateway/rules.py` |
| Private data check | finds phone numbers, emails and card numbers in emails going outside the company | `gateway/private_data.py` |
| Limits | a refund above ₹5,000 asks a human | `gateway/rules.py` |
| Human approval | a page with Approve and Reject buttons | `web/app/page.js` |
| History | saves every action, the decision and the reason | `gateway/database.py` |

`gateway/main.py` is the web API that joins these parts. `gateway/tools.py` has
the practice tools.

## Five design choices to explain

1. **The gateway runs the tool, not the agent.** If the agent ran it, a tricked
   agent could simply skip the check.
2. **It fails closed.** If the check has an error, the action is blocked. If the
   history can't be saved, the tool doesn't run.
3. **There are two keys.** The agent's key can ask for actions. Only the
   reviewer's key can approve them, so an agent can't approve itself.
4. **An approval runs the saved details.** The agent can't show a human one
   refund and then run another.
5. **An action runs once.** The database changes `waiting` to `running` in one
   step, so two quick clicks on Approve can't pay a refund twice.

## What it can't do yet

- It doesn't look for prompt injection. That is Level 2.
- Many small refunds, such as ten of ₹4,999, are each allowed. Level 2 adds a
  rate limit.
- It checks private data only in emails going outside the company, and it can
  miss data written in words, such as "nine eight seven".
- The history stores the full details, including private data. Level 2 hides it.
- All reviewers share one key, so the history doesn't show who approved.
- `demo_agent.py` is a fixed list of actions, not a real AI agent.

## Database

It uses SQLite, one local file, so there is nothing to install. To use
PostgreSQL, add this line to `.env`:

```
DATABASE_URL=postgresql+psycopg://user:password@localhost/gateway
```
