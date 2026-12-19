# Claude Cert Prep

Small, self-contained Python examples of common LLM patterns: a fixed workflow and the same task as an agent, a tool-use loop, tool hooks, and a generate-then-critique refinement loop.

## Scripts

| Script | Pattern | Provider |
|---|---|---|
| `workflow_sample.py` | Workflow (not an agent): a support ticket goes through routing (classify, then code picks the branch), chaining (draft a reply), and a gate (check for a refund promise and rewrite if found). Always 3 or 4 calls in a fixed order. | Anthropic API |
| `agent_sample.py` | Agent: the same kind of billing ticket, but Claude decides which tools to call (`get_order`, `search_policy`, `escalate_to_human`, all with sample data) and when it is done. The loop is capped at 10 turns, and each iteration's tool calls and results are printed. | Anthropic API |
| `agentic_loop.py` | Agentic tool-use loop: Claude calls a local `get_stock_price` tool (mock data) until it can answer. | Anthropic API |
| `agentic_loop_demo.py` | Agentic loop with two tools (`get_weather` with sample data for Mumbai, Delhi and Bengaluru, and a `calculator`). Claude runs several tools per turn, and tool errors go back to Claude with `is_error: true` so it can recover instead of the loop crashing. Each turn's tool calls and results are printed. | Anthropic API |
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

- `ANTHROPIC_API_KEY` is used by `workflow_sample.py`, `agent_sample.py`, `agentic_loop.py`, `agentic_loop_demo.py` and the live mode of `hooks_demo.py`.
- `GEMINI_API_KEY` (or `GOOGLE_API_KEY`) is used by `iterative_refine.py`.

## Running

```bash
python workflow_sample.py
python agent_sample.py           # prints each iteration's tool calls and results

python agentic_loop.py
python agentic_loop_demo.py      # weather + calculator; prints each turn

python hooks_demo.py --offline   # no API key or network needed; simulated tool calls
python hooks_demo.py             # live: a real Claude agent chooses the tools

python iterative_refine.py
```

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

## Notes

- `iterative_refine.py` uses `gemini-3.5-flash-lite`. Google has retired `gemini-2.5-flash` for new API users, so the old model name returns `404 NOT_FOUND`.
- `workflow_sample.py`, `agent_sample.py` and `agentic_loop_demo.py` use `claude-sonnet-5-5`, which thinks by default, so a response can start with a thinking block. These scripts read only the `text` blocks instead of `content[0]`. The thinking itself comes back empty by default, so it isn't printed.
- The stock prices in `agentic_loop.py` and the weather in `agentic_loop_demo.py` are hard-coded sample values, not live data.
