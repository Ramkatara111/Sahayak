import json

from google.genai import types

from config import CHAT_MODEL
from llm import client


PROMPT = """Read this Indian government certificate (income / caste / domicile).
Return ONLY JSON with these keys, using null if not present:
{"age": integer or null,
 "annual_income": integer in rupees or null,
 "category": one of "General","OBC","SC","ST","EWS" or null,
 "state": Indian state name or null,
 "gender": "Male","Female","Other" or null}
Income may be written as digits, in lakh (e.g. "2.4 lakh" = 240000) or in words; convert it
to a plain integer. If only a MONTHLY income is given, multiply it by 12.
Do not guess values that are not on the document."""


def extract_fields(file_bytes: bytes, mime_type: str) -> dict:
    r = client().models.generate_content(
        model=CHAT_MODEL,
        contents=[types.Part.from_bytes(data=file_bytes, mime_type=mime_type), PROMPT],
        config=types.GenerateContentConfig(response_mime_type="application/json"),
    )
    data = json.loads(r.text)
    return {k: v for k, v in data.items() if v is not None}
