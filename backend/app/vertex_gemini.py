import os
import pandas as pd
from typing import List
import google.generativeai as genai


def gemini_roadmap_text(role_row, missing_names: List[str], course_rows: pd.DataFrame) -> str:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        return "[Gemini] API key missing. Set GEMINI_API_KEY env var."

    genai.configure(api_key=api_key)
    model = genai.GenerativeModel("gemini-1.5-flash")

    desc = role_row.description
    # Build a clean course list string
    crs_rows = []
    for _, r in course_rows.iterrows():
        title = str(r.get('title', ''))
        provider = str(r.get('provider', ''))
        weeks = str(r.get('duration_weeks', ''))
        url = str(r.get('url', ''))
        crs_rows.append(f"- {title} ({provider}, {weeks}w) - {url}")
    crs = "\n".join(crs_rows) or "- (Add courses soon)"

    prompt = f"""
You are a supportive career mentor. Ground your response ONLY in the provided facts.

Facts:
- Role: {role_row.title}. Description: {desc}
- Missing skills: {', '.join(missing_names) if missing_names else 'None'}
- Courses:
{crs}

Tasks:
1) Explain why this role fits the user.
2) Give a 4-week learning plan referencing the courses when relevant.
3) Encouraging tone; avoid risky or prescriptive advice.
"""
    resp = model.generate_content(prompt)
    return resp.text or "(No response)"

