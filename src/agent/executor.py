import json

from agent.tools import AVAILABLE_FUNCTIONS


def execute_tool(item) -> dict:
    function_name = item.name

    if function_name not in AVAILABLE_FUNCTIONS:
        raise ValueError(f"Unknown tool: {function_name}")

    arguments = json.loads(item.arguments)
    function = AVAILABLE_FUNCTIONS[function_name]

    result = function(**arguments)

    return {
        "type": "function_call_output",
        "call_id": item.call_id,
        "output": json.dumps(result, ensure_ascii=False)
    }