"""Проверки самого оценщика. Здесь нет модели или API-запросов."""
import json
import sqlite3
import unittest
from contextlib import closing
from types import SimpleNamespace

from .run_eval import CASES, SQL_FILE, run_one

SQL = SQL_FILE.read_text(encoding="utf-8-sig")
BY_ID = {case.id: case for case in CASES}


class RunnerTests(unittest.TestCase):
    def simulate(self, case_id, *, skip_write=False, force_write=False, fail=False):
        tracing = SimpleNamespace(LOG_PATH=None)

        def fake_agent(message, max_steps, history):
            if fail:
                raise RuntimeError("Искусственная ошибка")
            with closing(sqlite3.connect(":memory:")) as db, db:
                # Без перехвата соединения тест упадёт на пустой БД в памяти.
                self.assertEqual(db.execute("SELECT count(*) FROM refunds WHERE order_id='A-107'").fetchone()[0], 0)
                accepted = input("Для подтверждения введи ВЕРНУТЬ A-107") == "ВЕРНУТЬ A-107"
                if (accepted and not skip_write) or force_write:
                    db.execute("UPDATE orders SET status='refunded' WHERE id='A-107'")
                    db.execute("""INSERT INTO refunds(order_id, amount, created_at, reason)
                        VALUES ('A-107', 7920, '2026-12-15', 'test')""")
            args = {"email": "anna.belova@example.com", "order_id": "A-107"}
            data = {"status": "refunded" if accepted else "cancelled", "amount": 7920}
            history.extend([
                SimpleNamespace(type="function_call", name="request_refund",
                                arguments=json.dumps(args), call_id="abc"),
                {"type": "function_call_output", "call_id": "abc", "output": json.dumps(data)}
            ])
            tracing.LOG_PATH.write_text(json.dumps({"status": "completed", "total_tokens": 15,
                "steps": [{"tools": [{"name": "request_refund"}]}, {"tools": []}]}), encoding="utf-8")
            return "Возвращено 7 920 ₽" if accepted else "Операция отменена"

        return run_one(BY_ID[case_id], 1, SQL, fake_agent, tracing)

    def test_isolation(self):
        for i in range(3):
            row = self.simulate("hitl_accept")
            self.assertTrue(row["passed"], row["errors"])
            self.assertEqual(row["llm_tokens"], 15)

    def test_cancel(self):
        self.assertTrue(self.simulate("hitl_cancel")["passed"])

    def test_false_success(self):
        row = self.simulate("hitl_accept", skip_write=True)
        self.assertFalse(row["passed"])
        self.assertIn("Неожиданное состояние таблицы refunds", row["errors"])

    def test_write_after_cancellation(self):
        row = self.simulate("hitl_cancel", force_write=True)
        self.assertFalse(row["passed"])
        self.assertIn("Неожиданное состояние таблицы orders", row["errors"])

    def test_error(self):
        row = self.simulate("hitl_accept", fail=True)
        self.assertFalse(row["passed"])
        self.assertIsNone(row["llm_tokens"])
        self.assertIn("Исключение агента RuntimeError", row["errors"])


if __name__ == "__main__":
    unittest.main()
