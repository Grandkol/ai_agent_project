from contextlib import closing

from agent.db_service import get_connection, fetch_order
from agent.config import CURRENT_DATE


def issue_certificate(email: str, order_id: str) -> dict:
    with closing(get_connection()) as db, db:
        db.execute("BEGIN IMMEDIATE")

        order = fetch_order(db, email, order_id)

        if order is None:
            return {
                "status": "not_found",
                "reason": "Заказ не найден"
            }

        certificate = db.execute(
            """
            SELECT created_at
            FROM certificates
            WHERE order_id = ?
            """,
            (order_id,)
        ).fetchone()

        if certificate is not None:
            return {
                "status": "already_issued",
                "order_id": order_id,
                "created_at": certificate["created_at"]
            }

        if order["order_status"] != "paid":
            return {
                "status": "denied",
                "reason": "Нужен оплаченный заказ"
            }

        progress = order["progress_pct"]

        if progress < 80:
            return {
                "status": "denied",
                "reason": f"Пройдено {progress}%, требуется минимум 80%"
            }

        issued_at = CURRENT_DATE.isoformat()

        db.execute(
            """
            INSERT INTO certificates (order_id, created_at)
            VALUES (?, ?)
            """,
            (order_id, issued_at)
        )

    return {
        "status": "issued",
        "order_id": order_id,
        "created_at": issued_at
    }