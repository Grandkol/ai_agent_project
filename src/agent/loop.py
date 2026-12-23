from openai import OpenAI

from agent.config import MODEL, MAX_STEPS
from agent.tools import TOOLS
from agent.prompts import SYSTEM_PROMPT
from agent.executor import execute_tool
from agent.citations import render_answer
from agent.security import get_session_email, visible_tools
from time import perf_counter
from agent.tracing import trace_run
import json

client = OpenAI()


def run_agent(
    user_message: str,
    max_steps: int = MAX_STEPS,
    history: list | None = None
) -> str:
    sources = {}
    if history is None:
        history = []

    history.append({
        "role": "user",
        "content": user_message
    })

    session_email = get_session_email(history)

    available_tools = visible_tools(
        TOOLS,
        session_email
    )

    with trace_run() as trace:

        for i in range(max_steps):

            step = {
                "step": i + 1,
                "tools": []
            }

            trace["steps"].append(step)

            start = perf_counter()

            response = client.responses.create(
                model=MODEL,
                instructions=SYSTEM_PROMPT,
                input=history,
                tools=available_tools,
                parallel_tool_calls=False
            )

            step["api_s"] = round(perf_counter() - start, 3)

            usage = response.usage

            step.update(
                input_tokens=usage.input_tokens,
                output_tokens=usage.output_tokens,
                total_tokens=usage.total_tokens
            )

            history.extend(response.output)

            tool_calls = [
                item for item in response.output
                if item.type == "function_call"
            ]

            if not tool_calls:
                trace["status"] = "completed"

                answer = render_answer(
                    response.output_text,
                    sources
                )

                history.append({
                    "role": "assistant",
                    "content": answer
                })

                return answer

            for item in tool_calls:

                tool = {
                    "name": item.name
                }

                step["tools"].append(tool)

                start = perf_counter()

                tool_result = execute_tool(item, session_email)

                tool["duration_s"] = round(
                    perf_counter() - start, 3
                )

                if item.name == "search_documents":
                    result = json.loads(tool_result["output"])

                    documents = result.get("documents", [])

                    for doc in documents:
                        sources[doc["ref"]] = (
                            doc["source"],
                            doc["title"]
                        )

                    tool["embedding_tokens"] = result.get(
                        "embedding_tokens", 0
                    )

                    tool["retrieved_documents"] = [
                        {
                            "ref": doc["ref"],
                            "source": doc["source"],
                            "title": doc["title"],
                            "score": doc["score"]
                        }
                        for doc in documents
                    ]

                    tool["embedding_tokens"] = result.get(
                        "embedding_tokens", 0
                    )

                    tool["retrieved_documents"] = [
                        {
                            "source": doc["source"],
                            "title": doc["title"],
                            "score": doc["score"]
                        }
                        for doc in result.get("documents", [])
                    ]

                history.append(tool_result)

        trace["status"] = "step_limit"

        message = (
            "Не удалось выполнить запрос "
            "за отведённое количество шагов."
        )

        history.append({
            "role": "assistant",
            "content": message
        })

        return message