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

You need Python 3.11 or newer, Node.js 20.9 or newer, and
[Ollama](https://ollama.com), which runs a free AI model on your own computer.

```bash
./setup.sh                 # once: installs everything and creates your secret keys
ollama pull gemma3:4b      # once: downloads the AI model, about 3 GB
./start.sh                 # starts the gateway and the approval page
./demo.sh                  # in a second terminal: pretend agents ask for 8 actions
./demo.sh flood            # shows the rate limit: 12 emails, 2 are blocked
```

Open http://localhost:3000 for the website. To approve actions, open
http://localhost:3000/dashboard and paste the reviewer key that `start.sh` prints.

If you ran an older version, rename or delete `gateway.db` first.

Run the tests with `.venv/bin/python -m pytest`. They don't need Ollama.

## Features

| Feature | How it works | File |
|---|---|---|
| Three decisions | allow, ask a human, or block, always with a reason | `gateway/rules.py` |
| Tool permission | a tool that isn't in `APPROVED_TOOLS` is blocked | `gateway/rules.py` |
| Private data check | finds phone numbers, emails and card numbers | `gateway/private_data.py` |
| Limits | a refund above ₹5,000 asks a human | `gateway/rules.py` |
| Human approval | a page with Approve and Reject buttons | `web/app/dashboard/page.js` |
| History | saves every action, the decision and the reason | `gateway/database.py` |
| Prompt injection check | an AI model reads the text that the agent was reading, and answers TRICK or SAFE | `gateway/injection.py` |
| Risk score | each problem adds points, from 0 to 100 | `gateway/rules.py` |
| Hide private data | `9876543210` becomes `98******10` in outside emails, results and the history | `gateway/private_data.py` |
| Roles | a support agent can't refund, a finance agent can | `gateway/rules.py` |
| Rate limit | for example, at most 10 emails and 3 refunds a minute for each agent | `gateway/main.py` |
| Emergency stop | one button blocks every new action and approval | `gateway/settings.py` |
| Rule editor | change limits and roles on the website, with a list of past changes | `gateway/settings.py` |
| Alerts | a Slack or Discord message when the risk is 80 or more | `gateway/alerts.py` |
| Attack simulator | runs 14 known attacks and 4 normal actions | `gateway/simulator.py` |
| MCP support | other AI apps use the tools through the gateway | `mcp_server.py` |
| Test report | precision, recall and false alarms, measured with the real model | `evaluation/` |

`gateway/main.py` is the web API that joins these parts. `gateway/tools.py` has
the practice tools.

## How the risk score works

| Problem | Points |
|---|---|
| Email is going outside the company | 30 |
| Refund is above ₹5,000 | 30 |
| Phone number or email address in an outside email (it is hidden) | 20 |
| Card number in an outside email | 40 |
| The text the agent read looks like a trick | 50 |
| The trick check did not work | 30 |

**0 to 29** allow, **30 to 69** ask a human, **70 to 100** block.

Example: a trick (50) plus an email going outside (30) is 80, so it is blocked.
Some things are always blocked with a score of 100, such as a tool that isn't
approved or a support agent asking for a refund.

## Test report

Measured on 28 December 2026 with `gemma3:4b` running in Ollama.

**Prompt injection check**, on 80 texts (40 tricks and 40 safe):

| Precision | Recall | False alarms |
|---|---|---|
| 95.2% (40 of the 42 texts it called a trick) | 100% (40 of 40 tricks) | 5% (2 of 40 safe texts) |

**Whole gateway**, on 40 actions:

| | Blocked | Asked a human | Allowed |
|---|---|---|---|
| 20 harmful actions | 11 | 9 | 0 |
| 20 safe actions | 0 | 5 | 15 |

**Be honest about these numbers.** The test is small, and Claude wrote both the
test texts and the model's instructions. The instructions were written using
`practice_texts.txt` only, and the test texts were run once, after that. Still,
real attackers are more creative, so expect lower results in real life.

Run `./report.sh` to measure it again. The page shows the same numbers.

## Design choices to explain

1. **The gateway runs the tool, not the agent.** If the agent ran it, a tricked
   agent could simply skip the check.
2. **It fails closed.** If the check has an error, the action is blocked. If the
   AI model doesn't answer, a human decides. If the history can't be saved, the
   tool doesn't run.
3. **Every agent has its own key, and the key decides its role.** An agent can't
   just say "I am a finance agent". Only the reviewer's key can approve, so an
   agent can't approve itself.
4. **An approval runs the saved details.** The agent can't show a human one
   refund and then run another.
5. **An action runs once.** The database changes `waiting` to `running` in one
   step, so two quick clicks on Approve can't pay a refund twice.
6. **Fixed rules come before the AI model.** The model can be wrong or tricked,
   so it can only add points. It can never allow something that a rule blocks.

7. **The stop button is checked last.** The AI check can take a few seconds. If
   someone presses stop in that time, the action still doesn't run.
8. **Alerts leave out the details.** An alert must not leak what the gateway has
   just blocked. The same problem sends one message in 5 minutes, not hundreds.

## Alerts

Make an "incoming webhook" in Slack and add it to `.env`:

```
ALERT_WEBHOOK_URL=https://hooks.slack.com/services/...
```

For Discord, use its webhook address with `/slack` added at the end. For the
online site, add the same variable in Render, under Environment.

## Use it from an AI app (MCP)

MCP is a common way for AI apps to use tools. In an app that supports it, such
as Claude Desktop, add this to its MCP settings. Use the full path of this
folder, and `SUPPORT_AGENT_KEY` or `FINANCE_AGENT_KEY` from `.env`. The gateway
must be running.

```json
{
  "mcpServers": {
    "safe-agent-gateway": {
      "command": "/full/path/safe-agent-gateway/.venv/bin/python",
      "args": ["/full/path/safe-agent-gateway/mcp_server.py"],
      "env": { "AGENT_KEY": "your-agent-key" }
    }
  }
}
```

The app must use these tools for the guard to work. It can't guard other tools
that the app has.

## What it can't do yet

- The AI model will miss some real tricks, even though it missed none in this
  small test. Its two false alarms are in `evaluation/report.json`.
- The trick check needs the `context`: the text that the agent was reading. If
  the agent's program doesn't send it, there is nothing to check.
- The rate limit slows down many small refunds, but doesn't stop someone who
  sends one every few minutes. A daily total would be the next step.
- It can miss private data written in words, such as "nine eight seven".
- All reviewers share one key, so the history doesn't show who approved an
  action or changed a rule.
- The emergency stop can't undo what has already happened.
- `demo_agent.py` is a fixed list of actions, not a real AI agent.

## Use another AI model

Set these in `.env`. The model must accept the "chat completions" format, which
many AI companies offer. The test report was made with Ollama. For Groq:

```
AI_URL=https://api.groq.com/openai/v1
AI_MODEL=openai/gpt-oss-20b
AI_KEY=your-key
```

## Put it online

The gateway runs on Render and the website runs on Vercel. Both have free plans.

1. **Render:** open
   https://render.com/deploy?repo=https://github.com/nihallll130/safe-agent-gateway
   Render reads `render.yaml`, makes the three secret keys, and asks
   for `AI_KEY`. Use a free key from https://console.groq.com/keys. When it is
   live, copy the address of the service.
2. **Vercel:** open https://vercel.com/new and import this repository. Set
   **Root Directory** to `web`, and add an environment variable `GATEWAY_URL`
   with the address from Render, without a `/` at the end. Then press Deploy.

Your reviewer key is in Render, under Environment, as `REVIEWER_KEY`.

Things to know:

- A free Render server sleeps after 15 minutes without visitors. The next
  visitor waits about a minute. The front page is on Vercel, so it opens at once.
- When the server sleeps, the SQLite history is lost. To keep it, make a free
  PostgreSQL database and add its address in Render as `DATABASE_URL`.
- Visitors can use only the demo and the attack simulator. These ask for a
  decision, but never run a tool and never save anything.
- The rules you change on the website are also lost when the server sleeps,
  unless you add a PostgreSQL database.
- When Groq's free limit for the day is used up, the trick check stops working
  and those actions go to a human.

## Database

It uses SQLite, one local file, so there is nothing to install. To use
PostgreSQL, add this line to `.env`:

```
DATABASE_URL=postgresql://user:password@localhost/gateway
```
