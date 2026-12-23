from datetime import date

from agent.config import CURRENT_DATE, REFUND_CUTOFF_DATE
from agent.db_service import get_order_by_id
import sqlite3

from contextlib import closing
from agent.db_service import (
    get_connection,
    get_order_by_id,
    fetch_order
)


def check_refund_eligibility(order: dict | None) -> dict:

    def deny(reason: str) -> dict:
        return {
            "eligible": False,
            "amount": 0,
            "reason": reason
        }

    if order is None:
        return deny("Заказ не найден")

    status = order["order_status"]

    if status == "refunded":
        return deny("Возврат уже оформлен")

    if status == "cancelled":
        return deny("Заказ отменён и не был оплачен")

    if status != "paid":
        return deny("Оплата заказа не подтверждена")

    start_date = date.fromisoformat(order["start_date"])

    if start_date > CURRENT_DATE:
        reason = "Курс ещё не начался"

    else:
        payment_date = date.fromisoformat(order["payment_date"])

        if payment_date < REFUND_CUTOFF_DATE:
            return deny(
                f"Курс уже начался, заказ оплачен до {REFUND_CUTOFF_DATE:%d.%m.%Y}"
            )

        if order["progress_pct"] >= 30:
            return deny("Пройдено 30% курса или больше")

        reason = "Дата оплаты подходит, пройдено меньше 30% курса"

    return {
        "eligible": True,
        "amount": order["amount"],
        "reason": reason
    }


def check_refund(email: str, order_id: str) -> dict:
    order = get_order_by_id(email, order_id)
    result = check_refund_eligibility(order)

    return {
        "order_id": order_id,
        **result
    }

def _commit_refund(
    email: str,
    order_id: str,
    amount: int
) -> dict:

    with closing(get_connection()) as db, db:
        db.execute("BEGIN IMMEDIATE")

        order = fetch_order(db, email, order_id)
        check = check_refund_eligibility(order)

        if not check["eligible"]:
            return {
                "status": "denied",
                "reason": check["reason"]
            }

        if check["amount"] != amount:
            return {
                "status": "cancelled",
                "reason": "Сумма изменилась"
            }

        db.execute(
            """
            INSERT INTO refunds (
                order_id, amount, created_at, reason
            )
            VALUES (?, ?, ?, ?)
            """,
            (
                order_id,
                amount,
                CURRENT_DATE.isoformat(),
                "По запросу покупателя"
            )
        )

        db.execute(
            """
            UPDATE orders
            SET status = 'refunded'
            WHERE id = ?
            """,
            (order_id,)
        )

    return {
        "status": "refunded",
        "order_id": order_id,
        "amount": amount
    }


def request_refund(email: str, order_id: str) -> dict:
    order = get_order_by_id(email, order_id)
    check = check_refund_eligibility(order)

    if not check["eligible"]:
        return {
            "status": "denied",
            "reason": check["reason"]
        }

    amount = check["amount"]
    phrase = f"ВЕРНУТЬ {order_id}"

    print("\n--- Подтверждение возврата ---")
    print(f"Почта: {email}")
    print(f"Заказ: {order_id}")
    print(f"Курс: {order['course_title']}")
    print(f"Сумма возврата: {amount} ₽")

    answer = input(
        f"Для возврата введи «{phrase}». "
        "Enter — отмена: "
    )

    if answer.strip() != phrase:
        return {
            "status": "cancelled",
            "order_id": order_id
        }

    try:
        return _commit_refund(email, order_id, amount)

    except sqlite3.Error:
        return {
            "status": "error",
            "reason": "Не удалось записать возврат"
        }
