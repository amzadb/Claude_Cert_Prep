from dotenv import load_dotenv
load_dotenv() #  Loads GOOGLE_API_KEY from .env file

import os
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

# Initialize the Gemini client (automatically picks up GEMINI_API_KEY)
client = genai.Client()
MODEL_ID = "gemini-3.5-flash-lite"

# 1. Define a structured schema for the Critic's evaluation
class CritiqueResult(BaseModel):
    passed: bool = Field(description="True only if ALL rubric criteria are met.")
    feedback: str = Field(
        description="Specific, actionable instructions on what to fix. Empty if passed."
    )

def generate_draft(
    base_task: str, requirements: str, previous_draft: str = "", feedback: str = ""
) -> str:
    """Generates an initial draft or refines a previous one based on feedback."""
    if not previous_draft:
        prompt = f"Task: {base_task}\n\nRequirements:\n{requirements}"
    else:
        prompt = (
            f"Task: {base_task}\n\n"
            f"Requirements:\n{requirements}\n\n"
            f"Previous Draft:\n{previous_draft}\n\n"
            f"Critique to Address:\n{feedback}\n\n"
            "Rewrite the draft to fix every issue mentioned in the critique."
        )

    response = client.models.generate_content(
        model=MODEL_ID,
        contents=prompt,
    )
    return response.text.strip()

def count_words(text: str) -> int:
    """Counts words in code. LLMs miscount, so countable rules never go to the Critic."""
    return len(text.split())

def evaluate_draft(draft: str, rubric: str) -> CritiqueResult:
    """Evaluates the draft against a strict rubric and returns structured feedback."""
    prompt = (
        "You are a strict editor. Evaluate the following draft against the rubric.\n"
        "Word count is checked separately in code, so do not judge length.\n\n"
        f"Rubric:\n{rubric}\n\n"
        f"Draft:\n{draft}"
    )

    response = client.models.generate_content(
        model=MODEL_ID,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=CritiqueResult,
            temperature=0.1,  # Low temperature for consistent evaluation
        ),
    )
    return CritiqueResult.model_validate_json(response.text)

def run_refinement_loop(
    base_task: str, rubric: str, max_words: int, max_iterations: int = 4
) -> tuple[str, bool]:
    """Runs the iterative generate-critique-refine loop. Returns (draft, passed)."""
    draft = ""
    feedback = ""
    # The Writer sees every rule up front, so the first draft can already aim for them
    requirements = f"Must be strictly under {max_words} words.\n{rubric}"

    for iteration in range(1, max_iterations + 1):
        print(f"\n--- Iteration {iteration} ---")
        draft = generate_draft(base_task, requirements, draft, feedback)
        print(f"Draft:\n{draft}\n")

        # Code check: word limit (exact)
        words = count_words(draft)
        length_ok = words < max_words
        print(f"Word count: {words} (limit: under {max_words}) -> {'OK' if length_ok else 'TOO LONG'}")

        # Critic check: judgment calls only (audience, features, tone, CTA)
        evaluation = evaluate_draft(draft, rubric)
        print(f"Critic passed: {evaluation.passed}")

        if length_ok and evaluation.passed:
            print("All criteria met! Stopping loop.")
            return draft, True

        problems = []
        if not length_ok:
            problems.append(
                f"The draft is {words} words. Cut it to under {max_words} words."
            )
        if not evaluation.passed and evaluation.feedback:
            problems.append(evaluation.feedback)
        feedback = " ".join(problems)
        print(f"Critique: {feedback}")

    print("\nMax iterations reached. Returning best effort.")
    return draft, False

if __name__ == "__main__":
    # Short task; the Writer also receives the word limit and rubric below
    initial_task = "Write a product announcement for our new noise-canceling headphones, AeroQuiet."

    # Countable rule: checked in Python, not by the Critic
    MAX_WORDS = 60

    # Judgment rules: checked by the Critic
    quality_rubric = """
    1. Must target remote software engineers working in noisy environments.
    2. Must mention two specific features: 45-hour battery life and multipoint Bluetooth.
    3. Must NOT use buzzwords like 'revolutionary', 'game-changer', or 'unparalleled'.
    4. Must end with a clear call-to-action to pre-order.
    """

    final_output, passed = run_refinement_loop(initial_task, quality_rubric, MAX_WORDS)
    heading = "Final Approved Output" if passed else "Best Effort (NOT approved)"
    print(f"\n=== {heading} ===\n{final_output}")
