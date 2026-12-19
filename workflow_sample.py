from dotenv import load_dotenv
load_dotenv() #  Loads ANTHROPIC_API_KEY from .env file

import anthropic

client = anthropic.Anthropic()
MODEL = "claude-sonnet-5-5"

def llm(prompt: str) -> str:
    """One LLM call. Each workflow step is a single call like this."""
    resp = client.messages.create(
        model=MODEL,
        max_tokens=1024,
        messages=[{"role": "user", "content": prompt}],
    )
    if resp.stop_reason == "refusal":
        raise RuntimeError(f"Claude declined the request: {resp.stop_details}")
    # The response can start with a thinking block (Sonnet 5.5 thinks by default),
    # so collect only the text blocks instead of reading content[0].
    return "".join(b.text for b in resp.content if b.type == "text").strip()

def support_workflow(ticket: str) -> str:
    # Step 1 - ROUTING: the LLM classifies, and CODE picks the branch
    category = llm(
        "Classify this support ticket. Reply with exactly one word: "
        f"billing, technical, or other.\n\nTicket: {ticket}"
    ).lower()

    prompts = {
        "billing":   "You are a billing specialist. Draft a polite reply:\n",
        "technical": "You are a tech-support engineer. Give troubleshooting steps:\n",
        "other":     "You are a friendly support agent. Draft a helpful reply:\n",
    }

    # Step 2 - CHAINING: the output of step 1 feeds step 2
    draft = llm(prompts.get(category, prompts["other"]) + ticket)

    # Step 3 - GATE: a programmatic check between steps
    verdict = llm(
        "Does this reply promise a refund? Answer only YES or NO.\n\n" + draft
    )
    if verdict.upper().startswith("YES"):
        draft = llm(
            "Rewrite this reply so it does NOT promise a refund, "
            "but says a specialist will review the request:\n\n" + draft
        )

    return draft  # Always exactly 3 or 4 calls, in a known order


print(support_workflow("I was charged twice for my subscription this month!"))