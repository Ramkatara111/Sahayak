"""One lazily-created Gemini client. Importing this never fails, even without an API key,
so the rule engine and API keep working when Gemini is not configured."""
from config import API_KEY

_client = None


class GeminiUnavailable(RuntimeError):
    pass


def client():
    global _client
    if _client is None:
        if not API_KEY:
            raise GeminiUnavailable("GEMINI_API_KEY is not set")
        from google import genai
        _client = genai.Client(api_key=API_KEY)
    return _client
