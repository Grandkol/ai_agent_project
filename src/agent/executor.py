import json

from agent.tools import AVAILABLE_FUNCTIONS
from agent.security import PUBLIC_TOOLS


def execute_tool(item, session_email: str | None) -> dict:
    name = item.name
    args = json.loads(item.arguments)

    if name not in AVAILABLE_FUNCTIONS or not isinstance(args, dict):
        result = {
            "error": "Неизвестный инструмент или неверные аргументы"
        }

    elif name in PUBLIC_TOOLS:
        result = AVAILABLE_FUNCTIONS[name](**args)

    elif not session_email:
        result = {
            "error": (
                "Нужен один email покупателя. "
                "Для смены адреса используй /reset."
            )
        }

    elif args.get("email") != session_email:
        result = {
            "error": "Адрес не совпадает с адресом текущего диалога"
        }

    else:
        result = AVAILABLE_FUNCTIONS[name](**args)

    return {
        "type": "function_call_output",
        "call_id": item.call_id,
        "output": json.dumps(result, ensure_ascii=False)
    }