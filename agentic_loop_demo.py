"""
Basic agentic loop with the Claude Messages API + tool use.
CCDV-F study demo.

Setup:
    pip install anthropic
    export ANTHROPIC_API_KEY=sk-ant-...
    python agentic_loop_demo.py
"""

from dotenv import load_dotenv
load_dotenv() #  Loads ANTHROPIC_API_KEY from .env file

import json
import anthropic

client = anthropic.Anthropic()          # reads ANTHROPIC_API_KEY from the environment
MODEL = "claude-sonnet-5-5"
MAX_TURNS = 10                          # safety cap so the loop can't run forever


# ---------------------------------------------------------------------------
# 1. Tools: the JSON schema Claude sees, plus the Python that actually runs
# ---------------------------------------------------------------------------
TOOLS = [
    {
        "name": "get_weather",
        "description": "Get the current weather for a city. Returns temperature in Celsius and conditions.",
        "input_schema": {
            "type": "object",
            "properties": {
                "city": {"type": "string", "description": "City name, e.g. 'Mumbai'"}
            },
            "required": ["city"],
        },
    },
    {
        "name": "calculator",
        "description": "Evaluate a basic arithmetic expression like '(31 * 9 / 5) + 32'.",
        "input_schema": {
            "type": "object",
            "properties": {
                "expression": {"type": "string", "description": "Arithmetic expression"}
            },
            "required": ["expression"],
        },
    },
]


def get_weather(city: str) -> dict:
    fake_data = {"mumbai": (31, "humid"), "delhi": (18, "hazy"), "bengaluru": (24, "cloudy")}
    if city.lower() not in fake_data:
        raise ValueError(f"No weather data for '{city}'")
    temp, cond = fake_data[city.lower()]
    return {"city": city, "temp_c": temp, "conditions": cond}


def calculator(expression: str) -> str:
    if not set(expression) <= set("0123456789+-*/(). "):
        raise ValueError("Only numbers and + - * / ( ) are allowed")
    return str(eval(expression))  # demo only: input is whitelisted above


TOOL_FUNCTIONS = {"get_weather": get_weather, "calculator": calculator}


def run_tool(name: str, tool_input: dict) -> tuple[str, bool]:
    """Run one tool. Returns (content, is_error)."""
    try:
        result = TOOL_FUNCTIONS[name](**tool_input)
        return json.dumps(result), False
    except Exception as e:
        # Send errors BACK to Claude (is_error=True) so it can recover,
        # instead of crashing the loop.
        return f"Error: {e}", True


# ---------------------------------------------------------------------------
# 2. The agentic loop
# ---------------------------------------------------------------------------
def run_agent(user_prompt: str) -> str:
    messages = [{"role": "user", "content": user_prompt}]

    for turn in range(1, MAX_TURNS + 1):
        response = client.messages.create(
            model=MODEL,
            max_tokens=1024,
            system="You are a helpful assistant. Use tools when you need data or arithmetic.",
            tools=TOOLS,
            messages=messages,
        )
        print(f"\n--- turn {turn} | stop_reason = {response.stop_reason} ---")

        # Always append Claude's FULL reply (text + tool_use blocks) to history.
        messages.append({"role": "assistant", "content": response.content})

        # Done: Claude answered without asking for a tool.
        if response.stop_reason != "tool_use":
            return "".join(b.text for b in response.content if b.type == "text")

        # Claude asked for one or more tools: run ALL of them,
        # and return every result in ONE user message.
        tool_results = []
        for block in response.content:
            if block.type == "tool_use":
                print(f"  tool call: {block.name}({block.input})")
                content, is_error = run_tool(block.name, block.input)
                print(f"  result:    {content}")
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,   # must match the tool_use block's id
                    "content": content,
                    "is_error": is_error,
                })

        messages.append({"role": "user", "content": tool_results})

    return "Stopped: hit MAX_TURNS without a final answer."


if __name__ == "__main__":
    answer = run_agent(
        "What's the weather in Mumbai and Delhi? "
        "Convert both temperatures to Fahrenheit, and tell me the difference."
    )
    print("\n=== FINAL ANSWER ===\n" + answer)