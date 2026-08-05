import re
from typing import Any

# Models sometimes echo "SEC. 2" or "Section 2" instead of the bare "2" our
# prompts ask for — shared by the summarizer and impact estimator so
# citation-matching against real section numbers isn't tripped up by
# formatting differences between them.
SECTION_PREFIX_RE = re.compile(r"(?i)^\s*sec(?:tion)?\.?\s*")


def strip_section_prefix(value: str) -> str:
    return SECTION_PREFIX_RE.sub("", value).rstrip(".").strip()


def extract_error_detail(body: Any, fallback: str) -> str:
    """The openai SDK's parsed error body varies by provider: a bare
    string, a {"error": "..."} dict, or a list containing {"error":
    {"message": "..."}}. Fall back to the SDK's own message (which embeds
    the raw body) if none of these match."""
    if isinstance(body, str):
        return body
    if isinstance(body, list) and body and isinstance(body[0], dict):
        body = body[0].get("error", body[0])
    if isinstance(body, dict):
        error = body.get("error")
        if isinstance(error, str):
            return error
        if isinstance(error, dict) and isinstance(error.get("message"), str):
            return error["message"]
        if isinstance(body.get("message"), str):
            return body["message"]
    return fallback
