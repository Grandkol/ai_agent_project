import json

from contextlib import contextmanager
from datetime import datetime, timezone
from time import perf_counter
from uuid import uuid4

from agent.config import MODEL, ROOT_DIR


LOG_PATH = ROOT_DIR / "logs" / "traces.jsonl"


@contextmanager
def trace_run():
    started = perf_counter()

    trace = {
        "run_id": uuid4().hex,
        "started_at": datetime.now(timezone.utc).isoformat(),
        "model": MODEL,
        "status": "running",
        "steps": []
    }

    try:
        yield trace

    except Exception as exc:
        trace["status"] = "error"
        trace["error_type"] = type(exc).__name__
        raise

    finally:
        trace["duration_s"] = round(
            perf_counter() - started, 3
        )

        trace["embedding_tokens"] = sum(
            tool.get("embedding_tokens", 0)
            for step in trace["steps"]
            for tool in step["tools"]
        )

        for key in ("input_tokens", "output_tokens", "total_tokens"):
            trace[key] = sum(
                step.get(key, 0)
                for step in trace["steps"]
            )

        try:
            LOG_PATH.parent.mkdir(parents=True, exist_ok=True)

            with LOG_PATH.open("a", encoding="utf-8") as file:
                file.write(
                    json.dumps(trace, ensure_ascii=False) + "\n"
                )

        except OSError as exc:
            print(f"Не удалось сохранить трейс: {exc}")