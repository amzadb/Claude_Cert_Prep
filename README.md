# Claude Cert Prep

Small, self-contained Python examples of common LLM patterns: a fixed workflow and the same task as an agent, a tool-use loop, an agent using web search, bash and a text editor, tool hooks, and a generate-then-critique refinement loop.

## Scripts

| Script | Pattern | Provider |
|---|---|---|
| `workflow_sample.py` | Workflow (not an agent): a support ticket goes through routing (classify, then code picks the branch), chaining (draft a reply), and a gate (check for a refund promise and rewrite if found). Always 3 or 4 calls in a fixed order. | Anthropic API |
| `agent_sample.py` | Agent: the same kind of billing ticket, but Claude decides which tools to call (`get_order`, `search_policy`, `escalate_to_human`, all with sample data) and when it is done. The loop is capped at 10 turns, and each iteration's tool calls and results are printed. | Anthropic API |
| `agentic_loop.py` | Agentic tool-use loop: Claude calls a local `get_stock_price` tool (mock data) until it can answer. | Anthropic API |
| `agentic_loop_demo.py` | Agentic loop with two tools (`get_weather` with sample data for Mumbai, Delhi and Bengaluru, and a `calculator`). Claude runs several tools per turn, and tool errors go back to Claude with `is_error: true` so it can recover instead of the loop crashing. Each turn's tool calls and results are printed. | Anthropic API |
| `live_fx_agent.py` | One agent using all three Anthropic-defined tools: `web_search` (a server tool Anthropic runs) finds today's USD→INR rate, `bash` (a client tool your code runs) does the conversions in Python, and the text editor (also a client tool) writes `fx_report.md` into `agent_workspace/`. Handles `pause_turn` and prints citations. | Anthropic API |
| `hooks_demo.py` | `tool_use`, `PreToolUse` and `PostToolUse` hooks: allow, deny or change a tool call before it runs, and audit it afterwards. | Claude Agent SDK |
| `iterative_refine.py` | Generator / critic loop: one call writes a draft, a second grades it against a rubric (structured output), repeated until it passes or hits the iteration limit. | Google Gemini |

## Slides

Concept decks live in `concept_decks/` as PDFs.

| Deck | Covers | Matching code |
|---|---|---|
| [Workflows vs Agents](concept_decks/Workflows%20vs%20Agents.pdf) | Who decides the next step: your code (workflow) or Claude (agent). The five workflow patterns, the agent loop on `stop_reason`, when to use which, and exam tips. | `workflow_sample.py`, `agent_sample.py` |
| [Iterative Refinement in Prompt Engineering](concept_decks/Iterative%20Refinement%20in%20Prompt%20Engineering.pdf) | What makes a good prompt, the CARE framework, a 5-step loop for refining prompts by hand, common failure modes and fixes, then automating the loop with a Writer + Critic and production guardrails. | `iterative_refine.py` |

## Setup

Requires Python 3.10 or newer.

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

`hooks_demo.py` also needs the Claude Code CLI. Recent versions of `claude-agent-sdk` bundle it; if you get a "CLI not found" error, install it with `npm install -g @anthropic-ai/claude-code`.

## API keys

Create a `.env` file in the project root (it is git-ignored):

```env
ANTHROPIC_API_KEY=your-anthropic-key
GEMINI_API_KEY=your-gemini-key
```

- `ANTHROPIC_API_KEY` is used by `workflow_sample.py`, `agent_sample.py`, `agentic_loop.py`, `agentic_loop_demo.py`, `live_fx_agent.py` and the live mode of `hooks_demo.py`.
- `GEMINI_API_KEY` (or `GOOGLE_API_KEY`) is used by `iterative_refine.py`.

## Running

```bash
python workflow_sample.py
python agent_sample.py           # prints each iteration's tool calls and results

python agentic_loop.py
python agentic_loop_demo.py      # weather + calculator; prints each turn
python live_fx_agent.py          # live web search; report saved to agent_workspace/fx_report.md

python hooks_demo.py --offline   # no API key or network needed; simulated tool calls
python hooks_demo.py             # live: a real Claude agent chooses the tools

python iterative_refine.py
```

### Example output: `workflow_sample.py`

One real run on the ticket "I was charged twice for my subscription this month!". The script prints only the final reply, not the individual steps. Claude's wording changes from run to run.

```text
**Subject: Re: Duplicate Charge on Your Subscription**

Hi [Customer Name],

Thank you for reaching out, and I'm sorry for the frustration this has caused. Being charged twice is not the experience we want for you, and I'd like to help get it sorted out.

I'm reviewing your account now to look into the charges. To help me do that quickly, could you please reply with:

- The last four digits of the card used for the charges
- The dates and amounts of the two charges, as shown on your statement
- The email address associated with your subscription, if it differs from this one

Once I have this information, I'll pass your request to a specialist on our billing team, who will review the charges and determine the appropriate next steps. We'll contact you with the outcome once the review is complete, which typically takes [X] business days.

We'll also look into what may have caused the issue. If you notice anything else unusual on your account in the meantime, please let me know.

Thank you for your patience and for being a valued customer. I'll follow up as soon as I have an update.

Kind regards,
[Your Name]
Billing Specialist, [Company Name]
[Contact Information]

---

**Tips for customizing:**
- If you can already see the charges in your system, skip the information request and tell the customer the case has been escalated for specialist review.
- Replace the review timeline with your actual turnaround time, and avoid giving a firm date unless you can meet it.
```

The reply is signed as a billing specialist because the routing step classified the ticket as `billing`. It doesn't promise a refund: it says a specialist will review the charges, which is what the gate step requires.

### Example output: `agent_sample.py`

One real run. Claude chose both tools in the first turn, then answered in the second. The tools Claude picks and its wording can change from run to run.

```text
==================== Iteration 1 ====================
Stop reason: tool_use
Tool call:   get_order({"order_id": "A100"})
Tool result: {"customer": "priya", "amount": 499, "charges": 2}
Tool call:   search_policy({"query": "duplicate charge refund"})
Tool result: "Duplicate charges are refunded automatically within 5 business days."

==================== Iteration 2 ====================
Stop reason: end_turn
Claude says: I checked order A100. It belongs to the customer Priya, the amount is 499, and it was charged twice, so this is a duplicate charge.

Under our policy, duplicate charges are refunded automatically within 5 business days. You don't need to do anything. The extra 499 should go back to the original payment method within that time.

If the refund hasn't shown up after 5 business days, contact us again and we'll escalate it.

==================== Final Answer ====================
(the same text as Claude's last message above)
```

`Stop reason: tool_use` means Claude wants tools run and the loop continues. `end_turn` means Claude is done. Compare with `workflow_sample.py`, where your code fixes the steps in advance.

### Example output: `agentic_loop_demo.py`

One real run on the prompt "What's the weather in Mumbai and Delhi? Convert both temperatures to Fahrenheit, and tell me the difference." Claude's choice of tool calls and its wording can change from run to run.

```text
--- turn 1 | stop_reason = tool_use ---
  tool call: get_weather({'city': 'Mumbai'})
  result:    {"city": "Mumbai", "temp_c": 31, "conditions": "humid"}
  tool call: get_weather({'city': 'Delhi'})
  result:    {"city": "Delhi", "temp_c": 18, "conditions": "hazy"}

--- turn 2 | stop_reason = tool_use ---
  tool call: calculator({'expression': '(31 * 9 / 5) + 32'})
  result:    "87.8"
  tool call: calculator({'expression': '(18 * 9 / 5) + 32'})
  result:    "64.4"

--- turn 3 | stop_reason = tool_use ---
  tool call: calculator({'expression': '87.8 - 64.4'})
  result:    "23.39999999999999"

--- turn 4 | stop_reason = end_turn ---

=== FINAL ANSWER ===
Here's the weather in both cities:

| City | Celsius | Fahrenheit | Conditions |
|--------|---------|------------|------------|
| Mumbai | 31°C | 87.8°F | Humid |
| Delhi | 18°C | 64.4°F | Hazy |

Mumbai is about **23.4°F** warmer than Delhi. That's a 13°C difference.
```

What this run shows:

- **Parallel tool calls.** In turns 1 and 2, Claude asked for two independent tool calls at once. The script ran both and sent both results back in one message.
- **Dependent calls wait for their inputs.** The subtraction in turn 3 needed both Fahrenheit values, so Claude asked for it only after turn 2's results came back. That's why the loop took 4 turns, not 2.
- **Tools return raw results; Claude presents them.** Python's floating-point maths returned `23.39999999999999`, and Claude rounded it to 23.4°F in the answer.
- **Error recovery isn't triggered here.** Every tool call succeeded, so no `is_error: true` result was sent. Ask about a city with no sample data, such as Chennai, to see Claude get the error back and respond to it.

### Example output: `iterative_refine.py`

The Writer drafts an AeroQuiet headphones announcement. Python checks the word limit (under 60 words), and the Critic grades the rest of the rubric (aimed at remote software engineers, mentions 45-hour battery and multipoint Bluetooth, no buzzwords such as "revolutionary", ends with a pre-order call to action). Below are two real runs: one where the Writer is told the rules up front, and one where it isn't.

#### Run 1: Writer given the rubric up front (current script)

The Writer's prompt includes the word limit and the rubric, so its first draft already aims for them.

```text
--- Iteration 1 ---
Draft:
Code without coffee shops or barking dogs. Meet AeroQuiet, the new noise-canceling headphones built for remote software engineers.

Block out distractions with 45-hour battery life and seamless multipoint Bluetooth switching between your laptop and phone. Stay in the zone all day long.

Pre-order your AeroQuiet headphones today.

Word count: 47 (limit: under 60) -> OK
Critic passed: True
All criteria met! Stopping loop.

=== Final Approved Output ===
[... same draft as iteration 1 ...]
```

#### Run 2: Writer given only the task (earlier version)

In an earlier version, the Writer saw only the one-line task and learned the rules from the critiques. The current script no longer runs this way; to reproduce it, pass an empty string as `requirements` to `generate_draft()`. Two long drafts are shortened below, marked `[...]`.

```text
--- Iteration 1 ---
Draft:
**Subject:** Silence the world. Amplify your sound. Meet AeroQuiet. 🎧
[... about 290 words of general marketing copy, 40-hour battery, 15% launch discount ...]

Word count: 291 (limit: under 60) -> TOO LONG
Critic passed: False
Critique: The draft is 291 words. Cut it to under 60 words. 1. The draft mentions a 40-hour battery life, but the rubric requires mentioning a 45-hour battery life. 2. The draft does not mention multipoint Bluetooth. 3. The call-to-action says 'Shop AeroQuiet Now', but the rubric requires ending with a clear call-to-action to pre-order.

--- Iteration 2 ---
Draft:
**Subject:** Meet AeroQuiet: The Ultimate Noise-Canceling Headphones

Silence the world and elevate your sound with AeroQuiet. Featuring industry-leading active noise cancellation, studio-grade acoustics, multipoint Bluetooth, and a massive 45-hour battery life, they are engineered for all-day comfort and focus.

Redefine what you hear.

[ **Pre-order AeroQuiet Today** ]

Word count: 48 (limit: under 60) -> OK
Critic passed: False
Critique: The draft misses the primary target audience of remote software engineers. It also uses the buzzword 'industry-leading', which violates the negative constraint against buzzwords.

--- Iteration 3 ---
Draft:
**Subject:** Code in peace: Meet the AeroQuiet headphones

Block out the endless ping of Slack notifications and loud coffee shop chatter. AeroQuiet headphones are built specifically for remote software engineers who need deep, uninterrupted focus to enter the flow state.

Featuring advanced active noise cancellation, studio-grade acoustics, seamless multipoint Bluetooth (switch effortlessly between your laptop and phone), and a 45-hour battery life, they are engineered for marathon coding sessions and all-day comfort.

Redefine your workspace.

[ **Pre-order AeroQuiet Today** ]

Word count: 80 (limit: under 60) -> TOO LONG
Critic passed: True
Critique: The draft is 80 words. Cut it to under 60 words.

--- Iteration 4 ---
Draft:
**Subject:** Code in peace: Meet AeroQuiet

Block out Slack pings and coffee shop chatter. AeroQuiet headphones are built for remote engineers who need deep focus.

Featuring advanced active noise cancellation, studio-grade acoustics, seamless device switching, and a 45-hour battery life, they are engineered for marathon coding sessions and all-day comfort.

Redefine your workspace.

[ **Pre-order AeroQuiet Today** ]

Word count: 58 (limit: under 60) -> OK
Critic passed: False
Critique: You missed one of the required features: multipoint Bluetooth was not explicitly mentioned. Additionally, the phrase 'Redefine your workspace' borders on buzzword territory, but the critical failure is the missing feature.

Max iterations reached. Returning best effort.

=== Best Effort (NOT approved) ===
[... same draft as iteration 4 ...]
```

What run 2 shows:

- **Countable rules belong in code.** The word limit is checked with `len(text.split())`, not by the Critic, because LLMs miscount words. In iteration 3 the Critic approved everything it was asked to judge, but the draft was 80 words, so Python failed it and told the Writer the exact count.
- **Judgment calls belong to the Critic.** Audience, required features, buzzwords and the call to action are all things code can't check reliably. Each critique pointed at one of them, and the next draft fixed it.
- **Fixing one thing can break another.** Cutting iteration 3 down to 58 words also cut "multipoint Bluetooth", so iteration 4 failed on a rule that had already passed. That's why every draft is checked against the whole rubric each time.
- **The cap matters.** No draft passed both checks, so `max_iterations=4` stopped the loop after 8 Gemini calls.
- **The heading tells the truth.** The output is labelled `Best Effort (NOT approved)` when the loop hits the cap. `Final Approved Output` appears only when a draft passes both the word check and the Critic.

#### What the two runs show together

| | Run 1: rubric up front | Run 2: task only |
|---|---|---|
| Iterations | 1 | 4 (hit the cap) |
| Gemini calls | 2 | 8 |
| Result | Approved | Best effort, not approved |

Telling the Writer the rules up front is the cheapest improvement: refinement loops are for fixing what slips through, not for teaching the Writer requirements it was never given. Keep the Critic and the code checks anyway. They still catch drafts that miss a rule, and when nothing slips through they cost only one extra call.

### Example output: `live_fx_agent.py`

One real run on 29 Dec 2026. Claude used one web search and one bash command, then answered. The long bash command and Claude's final message are shortened below, marked `[...]`. The rate, sources and wording change from run to run.

```text
[web_search, run by Anthropic] {'query': 'USD to INR exchange rate today'}

[claude] Results vary a bit by source. I'll use usd.currencyrate.today because it's clearly dated today (29/12/2026), uses the mid-market rate, and gives the most precise figure (93.4807).

[bash, run by you] {'command': 'cd ~ && python3 - <<\'EOF\'\nfrom datetime import datetime, timezone\nrate = 93.4807\n[...]\nopen("fx_report.md","w").write(md)\nEOF\ncat fx_report.md; realpath fx_report.md'}
   -> 250 USD = 23,370.17 INR
1000 USD = 93,480.70 INR
5000 USD = 467,403.50 INR
[...]

[claude] I created `fx_report.md` using today's mid-market rate of **1 USD = 93.4807 INR**.

**Rate:** As of 03:00 UTC today,

[claude] one US dollar equals ₹93.48
   cite -> https://usd.currencyrate.today/inr

[claude] , and

[claude] the current exchange rate is 93.4807
   cite -> https://usd.currencyrate.today/inr

[claude]  (from https://usd.currencyrate.today/inr). I looked it up at 09:27:29 UTC on 29 Dec 2026.
[... conversion table, other sources (BookMyForex 93.75, XE 93.4214), a rounding note ...]

Usage: Usage(... input_tokens=14759, output_tokens=697, ...)

===== fx_report.md =====
# USD → INR Exchange Report

- **Rate:** 1 USD = 93.4807 INR (mid-market)
- **Source:** https://usd.currencyrate.today/inr
- **Rate timestamp (per source):** 29 Dec 2026, 03:00 UTC
- **Lookup time:** 2026-12-29 09:27:29 UTC

| USD | INR |
|---:|---:|
| 250 | ₹23,370.17 |
| 1,000 | ₹93,480.70 |
| 5,000 | ₹467,403.50 |

_Note: Mid-market rate for reference only; bank and transfer rates will differ. Other sources checked today: BookMyForex showed 93.75 (interbank, 29-12-2026 05:05:45), XE showed 93.4214 (28 Dec 2026, 07:24 UTC)._
```

What this run shows:

- **Server tool vs client tools.** `web_search` ran on Anthropic's side, so the script did nothing for it. `bash` ran on your machine, and the script sent its output back as a `tool_result`.
- **Citations split Claude's text.** Each `cite ->` line marks a sentence backed by a search result. The API returns a cited sentence as its own text block, which is why Claude's answer is broken into short `[claude]` pieces.
- **Arithmetic is done in code.** Claude used Python for the conversions rather than working them out itself. It even noticed that the source's own table differs by 5 paise, because the source uses more decimal places than the 93.4807 it shows.
- **`cd ~` stayed in the workspace.** Claude ran `cd ~` again, but `HOME` now points to `agent_workspace/`, so the report was saved there and printed at the end.
- **This time Claude used bash to write the file.** The prompt allows either bash or the text editor tool, and Claude chooses. In other runs it may create `fx_report.md` with the text editor instead.

## Notes

- `iterative_refine.py` uses `gemini-3.5-flash-lite`. Google has retired `gemini-2.5-flash` for new API users, so the old model name returns `404 NOT_FOUND`.
- `workflow_sample.py`, `agent_sample.py` and `agentic_loop_demo.py` use `claude-sonnet-5-5`, which thinks by default, so a response can start with a thinking block. These scripts read only the `text` blocks instead of `content[0]`. The thinking itself comes back empty by default, so it isn't printed.
- The stock prices in `agentic_loop.py` and the weather in `agentic_loop_demo.py` are hard-coded sample values, not live data.
- `live_fx_agent.py` uses real web search, so each run costs a little more (search fees plus `claude-opus-5-5` tokens) and the rate changes from day to day.
- On Windows, the `bash` tool in `live_fx_agent.py` runs in Git Bash, which is installed with Git for Windows. The script points `python3` at your real `python`, sets `HOME` to `agent_workspace/` so `cd ~` stays there, and makes Python write UTF-8 files (for the ₹ symbol).
- `live_fx_agent.py` is not a sandbox. The text editor tool can only touch `agent_workspace/`, but bash commands can reach anything your user account can. Run it only on your own machine, or inside a container.
