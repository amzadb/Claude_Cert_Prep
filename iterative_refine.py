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

def generate_draft(base_task: str, previous_draft: str = "", feedback: str = "") -> str:
    """Generates an initial draft or refines a previous one based on feedback."""
    if not previous_draft:
        prompt = f"Task: {base_task}"
    else:
        prompt = (
            f"Task: {base_task}\n\n"
            f"Previous Draft:\n{previous_draft}\n\n"
            f"Critique to Address:\n{feedback}\n\n"
            "Rewrite the draft to fix every issue mentioned in the critique."
        )

    response = client.models.generate_content(
        model=MODEL_ID,
        contents=prompt,
    )
    return response.text.strip()

def evaluate_draft(draft: str, rubric: str) -> CritiqueResult:
    """Evaluates the draft against a strict rubric and returns structured feedback."""
    prompt = (
        "You are a strict editor. Evaluate the following draft against the rubric.\n\n"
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

def run_refinement_loop(base_task: str, rubric: str, max_iterations: int = 4) -> str:
    """Runs the iterative generate-critique-refine loop."""
    draft = ""
    feedback = ""

    for iteration in range(1, max_iterations + 1):
        print(f"\n--- Iteration {iteration} ---")
        draft = generate_draft(base_task, draft, feedback)
        print(f"Draft:\n{draft}\n")

        evaluation = evaluate_draft(draft, rubric)
        print(f"Passed: {evaluation.passed}")

        if evaluation.passed:
            print("All criteria met! Stopping loop.")
            return draft

        feedback = evaluation.feedback
        print(f"Critique: {feedback}")

    print("\nMax iterations reached. Returning best effort.")
    return draft

if __name__ == "__main__":
    # Intentionally vague initial task to trigger refinement
    initial_task = "Write a product announcement for our new noise-canceling headphones, AeroQuiet."

    # Strict rubric that forces targeted tweaks across iterations
    quality_rubric = """
    1. Must be strictly under 60 words.
    2. Must target remote software engineers working in noisy environments.
    3. Must mention two specific features: 45-hour battery life and multipoint Bluetooth.
    4. Must NOT use buzzwords like 'revolutionary', 'game-changer', or 'unparalleled'.
    5. Must end with a clear call-to-action to pre-order.
    """

    final_output = run_refinement_loop(initial_task, quality_rubric)
    print(f"\n=== Final Approved Output ===\n{final_output}")
