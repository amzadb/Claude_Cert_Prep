from dotenv import load_dotenv
load_dotenv() #  Loads ANTHROPIC_API_KEY from .env file

import json
import anthropic

client = anthropic.Anthropic()
MODEL = "claude-sonnet-5-5"

# ---- Real Python functions the agent can use (fake data for demo) ----
ORDERS = {"A100": {"customer": "priya", "amount": 499, "charges": 2}}

def get_order(order_id: str) -> dict:
    return ORDERS.get(order_id, {"error": "order not found"})

def search_policy(query: str) -> str:
    return "Duplicate charges are refunded automatically within 5 business days."

def escalate_to_human(reason: str) -> str:
    return f"Escalated to human team. Ticket #T-{abs(hash(reason)) % 10000}"

TOOL_FUNCS = {
    "get_order": get_order,
    "search_policy": search_policy,
    "escalate_to_human": escalate_to_human,
}

# ---- Tool schemas the model sees ----
TOOLS = [
    {
        "name": "get_order",
        "description": "Look up an order by ID. Returns customer, amount, and number of charges.",
        "input_schema": {
            "type": "object",
            "properties": {"order_id": {"type": "string"}},
            "required": ["order_id"],
        },
    },
    {
        "name": "search_policy",
        "description": "Search the company refund/billing policy.",
        "input_schema": {
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
        },
    },
    {
        "name": "escalate_to_human",
        "description": "Escalate to a human when the issue can't be resolved with policy.",
        "input_schema": {
            "type": "object",
            "properties": {"reason": {"type": "string"}},
            "required": ["reason"],
        },
    },
]


def run_agent(task: str, max_turns: int = 10) -> str:
    messages = [{"role": "user", "content": task}]

    for turn in range(1, max_turns + 1):            # guardrail: cap the loop
        print(f"\n{'=' * 20} Iteration {turn} {'=' * 20}")
        resp = client.messages.create(
            model=MODEL,
            max_tokens=1024,
            system="You are a support agent. Use tools to investigate before answering.",
            tools=TOOLS,
            messages=messages,
        )
        messages.append({"role": "assistant", "content": resp.content})
        print(f"Stop reason: {resp.stop_reason}")

        # Show anything Claude said in this turn (text between tool calls)
        for block in resp.content:
            if block.type == "text" and block.text.strip():
                print(f"Claude says: {block.text.strip()}")

        # The MODEL decides when it's done
        if resp.stop_reason != "tool_use":
            return "".join(b.text for b in resp.content if b.type == "text")

        # Run every tool the model asked for and send the results back
        results = []
        for block in resp.content:
            if block.type == "tool_use":
                print(f"Tool call:   {block.name}({json.dumps(block.input)})")
                try:
                    output = TOOL_FUNCS[block.name](**block.input)
                    print(f"Tool result: {json.dumps(output)}")
                    results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": json.dumps(output),
                    })
                except Exception as e:
                    print(f"Tool error:  {e}")
                    results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": f"Error: {e}",
                        "is_error": True,
                    })
        messages.append({"role": "user", "content": results})

    return "Stopped: reached max_turns without finishing."


final = run_agent("Order A100 was charged twice. Please sort it out.")
print(f"\n{'=' * 20} Final Answer {'=' * 20}\n{final}")