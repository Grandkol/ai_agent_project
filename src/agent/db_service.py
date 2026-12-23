import sqlite3
from contextlib import closing
from agent.config import DB_PATH

def get_connection() -> sqlite3.Connection:
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def get_orders(email: str) -> list[dict] | None:
    query = ("SELECT o.id AS order_id, cr.title as course_title, o.status as order_status, "
             "o.amount, o.created_at as payment_date, o.progress_pct as progress_pct, cr.start_date, cr.status as course_status "
             "FROM orders o "
             "JOIN customers c ON o.customer_id = c.id "
             "JOIN courses cr ON o.course_id = cr.id "
             "WHERE c.email = ?")
    with closing(get_connection()) as connection:
        rows = connection.execute(query, (email,)).fetchall()

        return [dict(row) for row in rows]


def fetch_order(
        db: sqlite3.Connection,
        email: str,
        order_id: str
) -> dict | None:
    query = """
            SELECT o.id         AS order_id, \
                   cr.title     AS course_title, \
                   o.status     AS order_status, \
                   o.amount, \
                   o.created_at AS payment_date, \
                   o.progress_pct, \
                   cr.start_date, \
                   cr.status    AS course_status
            FROM orders o
                     JOIN customers c ON o.customer_id = c.id
                     JOIN courses cr ON o.course_id = cr.id
            WHERE c.email = ? \
              AND o.id = ? \
            """

    row = db.execute(query, (email, order_id)).fetchone()

    return dict(row) if row is not None else None


def get_order_by_id(email: str, order_id: str) -> dict | None:
    with closing(get_connection()) as db:
        return fetch_order(db, email, order_id)


