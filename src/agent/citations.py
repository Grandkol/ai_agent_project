import re


MARKER = re.compile(r"\[\[(S\d+)\]\]")

RAW_SOURCE = re.compile(
    r"^\s*(?:[-*•#>]\s*)*(?:источники?|sources?)\s*[:：]"
    r"|\b[\w.-]+\.md\b",
    re.IGNORECASE
)


def render_answer(text: str, sources: dict) -> str:
    lines = [
        line for line in text.splitlines()
        if not RAW_SOURCE.search(line)
    ]

    text = "\n".join(lines)

    refs = dict.fromkeys(MARKER.findall(text))

    body = MARKER.sub("", text).strip()

    if not body:
        return "Не удалось сформировать ответ по найденным данным."

    citations = []

    for ref in refs:
        if ref in sources:
            filename, title = sources[ref]

            citations.append(
                f"Источник: {filename}, раздел «{title}»"
            )

    return "\n\n".join([body, *citations])
