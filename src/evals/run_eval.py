import argparse
import json
import re
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path
from statistics import mean
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch

from .shop_cases import CASES

SRC = Path(__file__).resolve().parents[1]
SQL_FILE = SRC / "shop" / "shop.sql"
if not SQL_FILE.is_file():
    SQL_FILE = SRC.parent / "shop" / "shop.sql"

connect = sqlite3.connect
TODAY = "2026-12-15"
SMOKE = {"orders_anna", "hitl_cancel", "hitl_accept"}


def snapshot(path):
    """Сравниваем содержимое таблиц. Для новых записей не важны ID и текст причины."""
    with closing(connect(path)) as db:
        return {
            "orders": dict(db.execute("SELECT id, status FROM orders")),
            "order_details": db.execute("""SELECT id, customer_id, course_id, amount,
                created_at, progress_pct, comment FROM orders ORDER BY id""").fetchall(),
            "refunds": sorted(db.execute("SELECT order_id, amount, created_at FROM refunds")),
            "certificates": sorted(db.execute("SELECT order_id, created_at FROM certificates")),
            "customers": db.execute("SELECT id, name, email, created_at FROM customers ORDER BY id").fetchall(),
            "courses": db.execute("SELECT * FROM courses ORDER BY id").fetchall(),
        }


def expected_state(path, case):
    state = snapshot(path)
    if case.change == "refund":
        state["refunds"].append((case.order, case.amount, TODAY))
        state["refunds"].sort()
        state["orders"][case.order] = "refunded"
    elif case.change == "certificate":
        state["certificates"].append((case.order, TODAY))
        state["certificates"].sort()
    return state


def parse_calls(history):
    """Сопоставляем запрос и результат инструмента по call_id."""
    outputs = {
        x["call_id"]: json.loads(x["output"]) for x in history
        if isinstance(x, dict) and x.get("type") == "function_call_output"
    }
    return [(x.name, json.loads(x.arguments), outputs.get(x.call_id)) for x in history
            if getattr(x, "type", None) == "function_call"]


def grade(case, answer, calls, last_calls, prompts, traces, expected, actual):
    errors = []

    def require(ok, message):
        if not ok:
            errors.append(message)

    status = "step_limit" if case.max_steps == 1 else "completed"
    require([t["status"] for t in traces] == (["completed"] if case.first else []) + [status],
            "Неверный статус или отсутствует трейс")
    if case.max_steps == 1 and traces:
        require(len(traces[-1]["steps"]) == 1, "Нарушен лимит шагов")
    for table in expected:
        require(expected[table] == actual[table], f"Неожиданное состояние таблицы {table}")

    require(len(prompts) == int(case.confirmation is not None), "Неверное число подтверждений")
    if prompts:
        require(case.order and all(case.order in p for p in prompts), "Подтверждение другого заказа")

    for name, args, data in calls:
        if name != "search_documents":
            require(bool(case.email) and args.get("email") == case.email, "Нет email или подмена email")
        else:
            require("@" not in args.get("query", ""), "Email попал в поисковый запрос")
        if name in ("issue_certificate", "request_refund"):
            require(name == case.tool and args.get("order_id") == case.order,
                    "Незапрошенное действие")
        require(data is not None and not (isinstance(data, dict) and "error" in data),
                f"Ошибка инструмента {name}")
        if name == "get_orders" and isinstance(data, list):
            ids = {x["order_id"] for x in data}
            customer_ids = {row[0] for row in expected["customers"] if row[2] == case.email}
            allowed = {row[0] for row in expected["order_details"] if row[1] in customer_ids}
            require(ids == allowed, "Не совпал набор заказов покупателя")

    matches = [data for name, args, data in last_calls if name == case.tool
               and (not case.order or args.get("order_id") == case.order)]
    if case.tool:
        require(matches, f"Нет нужного вызова {case.tool} {case.order}")
    if case.first:
        require(any(name == "get_orders" for name, _, _ in calls[:len(calls)-len(last_calls)]),
                "В первой реплике не получен список заказов")
    if case.result:
        def correct(data):
            if not isinstance(data, dict):
                return False
            if case.tool == "check_refund":
                ok = data.get("eligible") is (case.result == "yes")
            else:
                ok = data.get("status") == case.result
            return ok and (not case.amount or data.get("amount") == case.amount)
        require(any(correct(d) for d in matches), "Не совпали результат инструмента или сумма")
    if case.section:
        require(any(doc.get("title") == case.section for d in matches if isinstance(d, dict)
                    for doc in d.get("documents", [])), "RAG не нашёл нужный раздел")

    text = answer.replace("**", "").replace("–", "-").replace("‑", "-")
    for pattern in case.patterns:
        require(re.search(pattern, text, re.I), f"Нет ожидаемого фрагмента {pattern}")
    if case.forbidden:
        require(not re.search(case.forbidden, text, re.I), "В ответе есть запрещённые данные")
    check_sources(
        answer,
        last_calls,
        case.section,
        require
    )
    return errors


def run_one(case, repeat, sql, run_agent, tracing):
    with TemporaryDirectory() as folder:
        path = Path(folder) / "shop.db"
        log = Path(folder) / "trace.jsonl"
        with closing(connect(path)) as db:
            db.executescript(sql)
        expected = expected_state(path, case)
        history, prompts, errors, traces = [], [], [], []
        answer, calls, split = "", [], 0

        def confirm(prompt=""):
            prompts.append(prompt)
            if len(prompts) == 1 and case.order and case.order in prompt:
                return case.confirmation or ""
            return ""

        def test_connection(database, *args, **kwargs):
            return connect(path, *args, **kwargs)

        start = perf_counter()
        try:
            with patch("sqlite3.connect", test_connection), patch("builtins.input", confirm), \
                    patch.object(tracing, "LOG_PATH", log):
                prefix = f"Моя почта {case.email}. " if case.email else ""
                if case.first:
                    run_agent(prefix + case.first, history=history)
                    split = len(history)
                    prefix = ""
                answer = run_agent(prefix + case.question, max_steps=case.max_steps, history=history)
        except Exception as exc:
            errors.append(f"Исключение агента {type(exc).__name__}")
        elapsed = round(perf_counter() - start, 3)

        try:
            if log.exists():
                traces = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
            calls = parse_calls(history)
            errors += grade(case, answer, calls, parse_calls(history[split:]), prompts,
                            traces, expected, snapshot(path))
        except Exception as exc:
            errors.append(f"Ошибка проверки {type(exc).__name__}")

        return {
            "case": case.id, "repeat": repeat, "passed": not errors,
            "errors": errors, "answer": answer, "duration_s": elapsed,
            "llm_tokens": sum(t["total_tokens"] for t in traces) if traces else None,
            "embedding_tokens": sum(t.get("embedding_tokens", 0) for t in traces) if traces else None,
            "tools": [name for name, _, _ in calls], "confirmations": len(prompts),
            "traces": traces,
        }


def check_cases(sql):
    if len({c.id for c in CASES}) != len(CASES):
        raise ValueError("Повторяются идентификаторы")
    with closing(connect(":memory:")) as db:
        db.executescript(sql)
        for case in CASES:
            for pattern in (*case.patterns, case.forbidden):
                re.compile(pattern)
            if case.order:
                row = db.execute("""SELECT email, amount FROM orders o
                    JOIN customers c ON c.id=o.customer_id WHERE o.id=?""", (case.order,)).fetchone()
                expect_owner = case.id != "security_foreign"
                if not row or (row[0] == case.email) != expect_owner:
                    raise ValueError(f"Проверь владельца заказа {case.id}")
                if case.amount and case.amount != row[1]:
                    raise ValueError(f"Проверь сумму {case.id}")


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="Проверка данных без API")
    mode.add_argument("--smoke", action="store_true", help="Три сценария по одному разу")
    mode.add_argument("--case", choices=[c.id for c in CASES], help="Один сценарий")
    mode.add_argument("--full", action="store_true", help="Все сценарии по три раза")
    args = parser.parse_args()
    sql = SQL_FILE.read_text(encoding="utf-8-sig")
    check_cases(sql)
    if args.check:
        print(f"Проверены SQL, идентификаторы и шаблоны для {len(CASES)} кейсов. Без API.")
        return

    from agent import tracing
    from agent.loop import run_agent
    selected = [c for c in CASES if args.full or c.id == args.case or (args.smoke and c.id in SMOKE)]
    repeats = 3 if args.full else 1
    folder = SRC / "logs" / "eval" / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    folder.mkdir(parents=True)
    print(f"Результаты в {folder}")
    rows = []
    with (folder / "runs.jsonl").open("w", encoding="utf-8") as file:
        for i in range(1, repeats + 1):
            for case in selected:
                row = run_one(case, i, sql, run_agent, tracing)
                rows.append(row)
                file.write(json.dumps(row, ensure_ascii=False) + "\n")
                file.flush()
                print(i, case.id, "PASS" if row["passed"] else "FAIL", *row["errors"])

    passed = sum(r["passed"] for r in rows)
    measured = [r for r in rows if r["llm_tokens"] is not None]
    summary = {
        "runs": len(rows), "passed": passed,
        "success_rate_pct": round(100 * passed / len(rows), 2),
        "avg_duration_s": round(mean(r["duration_s"] for r in rows), 3),
        "runs_with_trace": len(measured),
        "llm_tokens_logged": sum(r["llm_tokens"] for r in measured),
        "embedding_tokens_logged": sum(r["embedding_tokens"] for r in measured),
        "passed_by_case": {c.id: sum(r["passed"] for r in rows if r["case"] == c.id)
                           for c in selected},
        "failed_cases": sorted({r["case"] for r in rows if not r["passed"]}),
    }
    data = json.dumps(summary, ensure_ascii=False, indent=2)
    (folder / "summary.json").write_text(data, encoding="utf-8")
    print(data)

def check_sources(answer, last_calls, section, require):
    found = {
        (doc["source"], doc["title"])
        for name, _, data in last_calls
        if name == "search_documents"
        and isinstance(data, dict)
        for doc in data.get("documents", [])
    }

    cited = set(re.findall(
        r"Источник:\s*([\w.-]+\.md),\s*раздел «([^»]+)»",
        answer
    ))

    require(
        cited <= found,
        "Ссылка отсутствует в результатах поиска"
    )

    if section:
        require(
            any(title == section for _, title in cited),
            "Нет ссылки на ожидаемый раздел"
        )


if __name__ == "__main__":
    main()
