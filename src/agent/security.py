import re


EMAIL_RE = re.compile(
    r"(?<![\w.%+@-])[\w.%+-]+@[\w-]+(?:\.[\w-]+)+(?![\w@-])"
)

PUBLIC_TOOLS = {"search_documents"}


def get_session_email(history: list) -> str | None:
    emails = set()

    for message in history:
        if isinstance(message, dict) and message.get("role") == "user":
            emails.update(
                EMAIL_RE.findall(message["content"].lower())
            )

    return next(iter(emails)) if len(emails) == 1 else None

def visible_tools(
    tools: list,
    session_email: str | None
) -> list:

    if session_email:
        return tools

    return [
        tool for tool in tools
        if tool["name"] in PUBLIC_TOOLS
    ]