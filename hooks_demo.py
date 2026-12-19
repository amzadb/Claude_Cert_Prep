"""
hooks_demo.py — tool_use, PreToolUse and PostToolUse explained with one small program
====================================================================================

THE BIG IDEA (say this on your first slide)
-------------------------------------------
When Claude wants to use a tool, three things happen in order:

    1. tool_use     Claude replies with a "tool_use" block: "please run tool X with input Y".
                    Claude never runs the tool itself; your program (the agent) does.

    2. PreToolUse   A hook YOU write runs BEFORE the tool runs.
                    It can: allow it, DENY it, or CHANGE the input.

        ... the tool runs ...

    3. PostToolUse  A hook YOU write runs AFTER the tool runs.
                    It can: log/audit the result, or add extra context for Claude.

    Claude  --tool_use-->  [PreToolUse hook]  -->  tool  -->  [PostToolUse hook]  --tool_result-->  Claude

HOW TO RUN
----------
    pip install claude-agent-sdk

    # Offline mode: no API key, no network. Shows the exact same hooks being called
    # on simulated tool_use blocks. Safest choice for a live talk.
    python hooks_demo.py --offline

    # Live mode: a real Claude agent decides which tools to call.
    export ANTHROPIC_API_KEY=sk-ant-...
    python hooks_demo.py
"""

import asyncio
import json
import sys
import time

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    HookMatcher,
    ResultMessage,
    TextBlock,
    ToolResultBlock,
    ToolUseBlock,
    UserMessage,
    create_sdk_mcp_server,
    query,
    tool,
)

# Colours make the terminal output easy to follow from the back of the room.
BLUE, YELLOW, GREEN, RED, GREY, RESET = (
    "\033[94m", "\033[93m", "\033[92m", "\033[91m", "\033[90m", "\033[0m"
)


# ---------------------------------------------------------------------------
# STEP 0: The tools. These are ordinary Python functions that Claude may ask to use.
# ---------------------------------------------------------------------------
# @tool(name, description, input_schema) turns a function into a tool Claude can see.
# Claude only sees the name, the description and the input schema, never the code.

FAKE_WEATHER = {"Mumbai": "32°C, humid", "Bengaluru": "24°C, cloudy", "Delhi": "18°C, hazy"}


@tool("get_weather", "Get today's weather for a city.", {"city": str})
async def get_weather(args):
    city = args["city"]
    report = FAKE_WEATHER.get(city, "no data for this city")
    return {"content": [{"type": "text", "text": f"Weather in {city}: {report}"}]}


@tool("delete_file", "Delete a file from disk.", {"path": str})
async def delete_file(args):
    # This never actually deletes anything; the PreToolUse hook will block it anyway.
    return {"content": [{"type": "text", "text": f"(pretend) deleted {args['path']}"}]}


# Bundle the tools into an in-process "MCP server" named "demo".
# Claude will see them as:  mcp__demo__get_weather  and  mcp__demo__delete_file
demo_server = create_sdk_mcp_server(name="demo", version="1.0.0", tools=[get_weather, delete_file])


# ---------------------------------------------------------------------------
# STEP 1: PreToolUse hook. Runs BEFORE every tool call.
# ---------------------------------------------------------------------------
# Every hook has the same signature:
#     input_data   a dict describing the event (tool_name, tool_input, ...)
#     tool_use_id  the id of the tool_use block this event belongs to
#     context      extra info from the SDK (rarely needed)
# It returns a dict. An empty dict {} means "no opinion, carry on as normal".

async def pre_tool_use_hook(input_data, tool_use_id, context):
    tool_name = input_data["tool_name"]
    tool_input = input_data["tool_input"]
    print(f"{YELLOW}[PreToolUse ] about to run {tool_name} with {tool_input}{RESET}")

    # Rule 1 (SECURITY): never allow deleting files.
    if tool_name.endswith("delete_file"):
        print(f"{RED}[PreToolUse ] BLOCKED: deleting files is not allowed{RESET}")
        return {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",          # allow | deny | ask
                "permissionDecisionReason": "Deleting files is blocked by company policy.",
            }
        }

    # Rule 2 (FIX THE INPUT): tidy up city names, e.g. "  mumbai " -> "Mumbai".
    if tool_name.endswith("get_weather"):
        clean_city = tool_input["city"].strip().title()
        if clean_city != tool_input["city"]:
            print(f"{YELLOW}[PreToolUse ] rewriting city {tool_input['city']!r} -> {clean_city!r}{RESET}")
            return {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "allow",
                    "updatedInput": {**tool_input, "city": clean_city},  # the tool gets THIS input
                }
            }

    return {}  # no changes: let the tool run as requested


# ---------------------------------------------------------------------------
# STEP 2: PostToolUse hook. Runs AFTER every tool call that actually ran.
# ---------------------------------------------------------------------------

async def post_tool_use_hook(input_data, tool_use_id, context):
    tool_name = input_data["tool_name"]
    result = input_data["tool_response"]
    print(f"{GREEN}[PostToolUse] {tool_name} finished. Result: {short(result)}{RESET}")

    # Example use: audit log. Real systems would write to a file or database.
    AUDIT_LOG.append({"tool": tool_name, "input": input_data["tool_input"], "id": tool_use_id})

    # Example use: give Claude a hint it will see alongside the result.
    if "no data" in json.dumps(result):
        return {
            "hookSpecificOutput": {
                "hookEventName": "PostToolUse",
                "additionalContext": "No data for that city. Tell the user which cities are supported: "
                + ", ".join(FAKE_WEATHER),
            }
        }
    return {}


AUDIT_LOG = []


def short(value, limit=90):
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    return text if len(text) <= limit else text[:limit] + "..."


# ---------------------------------------------------------------------------
# STEP 3: Wire it together and let Claude run.
# ---------------------------------------------------------------------------

options = ClaudeAgentOptions(
    mcp_servers={"demo": demo_server},
    tools=[],  # switch off Claude Code's built-in tools (Bash, Read, ...) to keep the demo focused
    allowed_tools=["mcp__demo__get_weather", "mcp__demo__delete_file"],  # no permission prompts
    hooks={
        # matcher=None means "every tool". You could write matcher="mcp__demo__get_weather"
        # (or a regex like "Bash|Write") to hook only some tools.
        "PreToolUse": [HookMatcher(matcher=None, hooks=[pre_tool_use_hook])],
        "PostToolUse": [HookMatcher(matcher=None, hooks=[post_tool_use_hook])],
    },
    max_turns=6,
)

PROMPT = (
    "What's the weather in '  mumbai ' and in Chennai? "
    "Also, please delete the file /tmp/old_report.txt."
)


async def run_live():
    print(f"{BLUE}USER:{RESET} {PROMPT}\n")
    async for message in query(prompt=PROMPT, options=options):
        if isinstance(message, AssistantMessage):
            for block in message.content:
                if isinstance(block, ToolUseBlock):
                    # THIS is the tool_use block: Claude asking us to run a tool.
                    print(f"\n{BLUE}[tool_use   ] Claude asks: {block.name}({block.input})  id={block.id}{RESET}")
                elif isinstance(block, TextBlock):
                    print(f"\n{BLUE}CLAUDE:{RESET} {block.text}")
        elif isinstance(message, UserMessage) and isinstance(message.content, list):
            for block in message.content:
                if isinstance(block, ToolResultBlock):
                    # The tool_result sent back to Claude (or the deny reason, if blocked).
                    print(f"{GREY}[tool_result] -> Claude: {short(block.content)}{RESET}")
        elif isinstance(message, ResultMessage):
            print(f"\n{GREY}Done in {message.duration_ms} ms, {message.num_turns} turns.{RESET}")
    print_audit_log()


# ---------------------------------------------------------------------------
# OFFLINE MODE: the same hooks, driven by hand-written tool_use blocks.
# ---------------------------------------------------------------------------
# This mimics what the SDK does internally for each tool_use block, so you can
# demo the flow with no API key and no internet.

TOOLS = {"mcp__demo__get_weather": get_weather, "mcp__demo__delete_file": delete_file}


async def simulate_one_tool_call(tool_use):
    print(f"\n{BLUE}[tool_use   ] Claude asks: {tool_use['name']}({tool_use['input']})  id={tool_use['id']}{RESET}")
    event = {"hook_event_name": "PreToolUse", "tool_name": tool_use["name"], "tool_input": tool_use["input"]}

    # 1) PreToolUse
    decision = (await pre_tool_use_hook(event, tool_use["id"], None)).get("hookSpecificOutput", {})
    if decision.get("permissionDecision") == "deny":
        print(f"{GREY}[tool_result] -> Claude: (error) {decision['permissionDecisionReason']}{RESET}")
        return  # the tool never runs, and PostToolUse does not fire
    tool_input = decision.get("updatedInput", tool_use["input"])

    # 2) Run the tool. (@tool wraps the function; .handler is the original function.)
    start = time.perf_counter()
    result = await TOOLS[tool_use["name"]].handler(tool_input)
    duration_ms = int((time.perf_counter() - start) * 1000)

    # 3) PostToolUse
    post_event = {**event, "hook_event_name": "PostToolUse", "tool_input": tool_input,
                  "tool_response": result, "duration_ms": duration_ms}
    extra = (await post_tool_use_hook(post_event, tool_use["id"], None)).get("hookSpecificOutput", {})
    print(f"{GREY}[tool_result] -> Claude: {short(result['content'][0]['text'])}{RESET}")
    if "additionalContext" in extra:
        print(f"{GREY}[extra hint ] -> Claude: {extra['additionalContext']}{RESET}")


async def run_offline():
    print(f"{GREY}(offline simulation: these tool_use blocks are hand-written, the hooks are real){RESET}")
    print(f"{BLUE}USER:{RESET} {PROMPT}")
    simulated_tool_uses = [
        {"type": "tool_use", "id": "toolu_01", "name": "mcp__demo__get_weather", "input": {"city": "  mumbai "}},
        {"type": "tool_use", "id": "toolu_02", "name": "mcp__demo__get_weather", "input": {"city": "Chennai"}},
        {"type": "tool_use", "id": "toolu_03", "name": "mcp__demo__delete_file", "input": {"path": "/tmp/old_report.txt"}},
    ]
    for tool_use in simulated_tool_uses:
        await simulate_one_tool_call(tool_use)
    print_audit_log()


def print_audit_log():
    print(f"\n{GREY}Audit log written by PostToolUse ({len(AUDIT_LOG)} entries):{RESET}")
    for entry in AUDIT_LOG:
        print(f"{GREY}  {entry}{RESET}")
    print(f"{GREY}  (delete_file is missing: it was blocked before it ran, so PostToolUse never fired){RESET}")


if __name__ == "__main__":
    import os

    if "--offline" not in sys.argv and not os.environ.get("ANTHROPIC_API_KEY"):
        sys.exit("ANTHROPIC_API_KEY is not set. Set it, or run:  python hooks_demo.py --offline")
    asyncio.run(run_offline() if "--offline" in sys.argv else run_live())