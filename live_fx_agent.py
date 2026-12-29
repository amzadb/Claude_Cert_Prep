"""
live_fx_agent.py -- one small agent that uses all three Anthropic tools together.

Task given to Claude:
  "Find today's USD->INR exchange rate, work out what 250, 1,000 and 5,000 USD
   are in INR, and save a short markdown report to fx_report.md."

What each tool does in this run:
  web_search   (SERVER tool) -> Anthropic runs the search and returns live results
                                plus citations. Your code does nothing for it.
  bash         (CLIENT tool) -> Claude asks for a shell command (e.g. a python3 -c
                                calculation); YOUR code runs it and returns stdout.
  text_editor  (CLIENT tool) -> Claude asks to create/view/edit fx_report.md;
                                YOUR code performs the file operation.

Run:
  pip install -r requirements.txt
  put ANTHROPIC_API_KEY in .env
  python live_fx_agent.py

On Windows the bash tool runs in Git Bash (installed with Git for Windows).
"""

from dotenv import load_dotenv
load_dotenv()  # Loads ANTHROPIC_API_KEY from .env file

import os
import shutil
import subprocess
from pathlib import Path

import anthropic

MODEL = "claude-opus-5-5"
WORKDIR = Path("./agent_workspace").resolve()   # every file op is confined here
WORKDIR.mkdir(exist_ok=True)

client = anthropic.Anthropic()

# ---------------------------------------------------------------------------
# 1. Tool definitions. Anthropic-defined tools need only `type` + `name`;
#    Claude already knows their schemas, so you don't write input_schema.
# ---------------------------------------------------------------------------
TOOLS = [
    {   # server tool: executed by Anthropic
        "type": "web_search_20250305",
        "name": "web_search",
        "max_uses": 3,
        "user_location": {"type": "approximate", "country": "IN",
                          "timezone": "Asia/Kolkata"},
    },
    {   # client tool: executed by you
        "type": "bash_20250124",
        "name": "bash",
    },
    {   # client tool: executed by you. Name is fixed for this version.
        "type": "text_editor_20250728",
        "name": "str_replace_based_edit_tool",
        "max_characters": 10000,       # truncates large `view` results
    },
]


# ---------------------------------------------------------------------------
# 2. Bash executor: ONE persistent shell, so `cd`, env vars, etc. carry over
#    between calls (that's the contract the bash tool expects).
# ---------------------------------------------------------------------------
def find_bash() -> str:
    """Linux/macOS have /bin/bash. On Windows, use Git Bash (installed with Git)."""
    if os.name != "nt":
        return "/bin/bash"
    git_bash = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Git" / "bin" / "bash.exe"
    if git_bash.exists():
        return str(git_bash)
    found = shutil.which("bash")
    if found:
        return found
    raise RuntimeError("bash not found. Install Git for Windows, which includes Git Bash.")


class BashSession:
    SENTINEL = "__CMD_DONE__"

    def __init__(self):
        self.start()

    def start(self):
        self.proc = subprocess.Popen(
            [find_bash()], cwd=WORKDIR, text=True,
            encoding="utf-8", errors="replace",   # Git Bash prints UTF-8 (e.g. ₹)
            env={
                **os.environ,
                "HOME": str(WORKDIR),   # so `cd ~` stays in the workspace (not a sandbox!)
                "PYTHONUTF8": "1",      # Python writes UTF-8 files, even on Windows
            },
            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        if os.name == "nt":
            # On Windows, `python3` in Git Bash is often the Microsoft Store
            # placeholder, so point it at the real `python`.
            self.proc.stdin.write('python3() { python "$@"; }\n')
            self.proc.stdin.flush()

    def run(self, command: str) -> str:
        # Real apps: add a timeout, an allow-list, and run inside a container.
        self.proc.stdin.write(f"{command}\necho {self.SENTINEL}\n")
        self.proc.stdin.flush()
        out = []
        for line in self.proc.stdout:
            if line.strip() == self.SENTINEL:
                break
            out.append(line)
        return "".join(out)[-10000:] or "(no output)"

    def restart(self) -> str:
        self.proc.kill()
        self.start()
        return "bash session restarted"


bash = BashSession()


def run_bash(inp: dict) -> str:
    if inp.get("restart"):
        return bash.restart()
    return bash.run(inp["command"])


# ---------------------------------------------------------------------------
# 3. Text editor executor: the 20250728 version has four commands:
#    view, create, str_replace, insert   (no undo_edit in this version)
# ---------------------------------------------------------------------------
def safe_path(p: str) -> Path:
    path = (WORKDIR / p).resolve()
    if not path.is_relative_to(WORKDIR):
        raise ValueError("path outside workspace")
    return path


def run_editor(inp: dict) -> str:
    cmd, path = inp["command"], safe_path(inp["path"])

    if cmd == "view":
        if path.is_dir():
            return "\n".join(sorted(x.name for x in path.iterdir()))
        lines = path.read_text(encoding="utf-8").splitlines()
        start, end = inp.get("view_range", [1, -1])
        end = len(lines) if end == -1 else end
        return "\n".join(f"{i}: {lines[i-1]}" for i in range(start, end + 1))

    if cmd == "create":
        path.write_text(inp["file_text"], encoding="utf-8")
        return f"created {path.name}"

    if cmd == "str_replace":
        text = path.read_text(encoding="utf-8")
        n = text.count(inp["old_str"])
        if n != 1:   # must match exactly once, or the edit is ambiguous
            return f"Error: old_str found {n} times; need exactly 1"
        path.write_text(text.replace(inp["old_str"], inp.get("new_str", "")), encoding="utf-8")
        return "replaced"

    if cmd == "insert":
        lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
        lines.insert(inp["insert_line"], inp["insert_text"].rstrip("\n") + "\n")
        path.write_text("".join(lines), encoding="utf-8")
        return "inserted"

    return f"Error: unknown command {cmd}"


CLIENT_TOOLS = {"bash": run_bash, "str_replace_based_edit_tool": run_editor}


# ---------------------------------------------------------------------------
# 4. The agent loop.
#    - stop_reason "tool_use"  -> Claude wants a CLIENT tool; run it, send result.
#    - stop_reason "pause_turn"-> a long SERVER-tool turn paused; resend as-is.
#    - stop_reason "end_turn"  -> done.
#    web_search never needs a tool_result from you: its server_tool_use +
#    web_search_tool_result blocks arrive already filled in.
# ---------------------------------------------------------------------------
def main():
    messages = [{
        "role": "user",
        "content": (
            "Find today's USD to INR exchange rate. Use bash (python3) to "
            "convert 250, 1000 and 5000 USD to INR. Then create fx_report.md "
            "with a small table, the rate, its source URL and the time of lookup."
        ),
    }]

    for step in range(15):                      # hard cap on iterations
        resp = client.messages.create(
            model=MODEL, max_tokens=4096, tools=TOOLS, messages=messages,
        )
        # Always append the assistant turn exactly as received (search
        # results carry encrypted_content that must be sent back unchanged).
        messages.append({"role": "assistant", "content": resp.content})

        for block in resp.content:
            if block.type == "text":
                print(f"\n[claude] {block.text}")
                for c in getattr(block, "citations", None) or []:
                    print(f"   cite -> {c.url}")
            elif block.type == "server_tool_use":
                print(f"\n[web_search, run by Anthropic] {block.input}")
            elif block.type == "tool_use":
                print(f"\n[{block.name}, run by you] {block.input}")

        if resp.stop_reason == "end_turn":
            break
        if resp.stop_reason == "pause_turn":
            continue                            # just resend to let it resume

        if resp.stop_reason == "tool_use":
            results = []
            for block in resp.content:
                if block.type != "tool_use":
                    continue
                try:
                    output, is_error = CLIENT_TOOLS[block.name](block.input), False
                except Exception as e:
                    output, is_error = f"Error: {e}", True
                print(f"   -> {output[:300]}")
                results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": output,
                    "is_error": is_error,
                })
            messages.append({"role": "user", "content": results})

    print(f"\nUsage: {resp.usage}")
    report = WORKDIR / "fx_report.md"
    if report.exists():
        print("\n===== fx_report.md =====\n" + report.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()