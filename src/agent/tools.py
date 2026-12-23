from agent.db_service import get_orders
from agent.refund_service import check_refund, request_refund
from agent.certificate_service import issue_certificate
from agent.rag import search_documents

TOOLS = [
    {
        "type": "function",
        "name": "search_documents",
        "description": (
            "Выполняет семантический поиск по базе знаний "
            "магазина онлайн-курсов. "
            "Используй для поиска информации о курсах, "
            "преподавателях, стоимости, датах начала и окончания, "
            "программах обучения, требованиях к оборудованию, "
            "правилах возврата и получения сертификатов. "
            "Для поиска не требуется email покупателя. "
            "Возвращает наиболее релевантные фрагменты документов."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": (
                        "Самостоятельный поисковый запрос на русском "
                        "языке с указанием названия курса, если оно "
                        "известно. Не включай персональные данные."
                    )
                }
            },
            "required": ["query"],
            "additionalProperties": False
        },
        "strict": True
    },
    {
        "type": "function",
        "name": "get_orders",
        "description": (
            "Получает список заказов покупателя по его email. "
            "Используй, когда пользователь хочет узнать "
            "информацию о своих заказах."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "email": {
                    "type": "string",
                    "description": "Email, который покупатель указал в чате"
                }
            },
            "required": ["email"],
            "additionalProperties": False
        },
        "strict": True
    },
    {
        "type": "function",
        "name": "check_refund",
        "description": (
            "Проверяет возможность возврата денежных средств "
            "по конкретному заказу покупателя. "
            "Возвращает возможность возврата, сумму и причину. "
            "Используй, когда пользователь спрашивает, "
            "можно ли вернуть деньги за курс. "
            "Этот инструмент только проверяет условия "
            "и не оформляет возврат."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "email": {
                    "type": "string",
                    "description": "Email, который покупатель указал в чате"
                },
                "order_id": {
                    "type": "string",
                    "description": "Номер заказа, например A-107"
                }
            },
            "required": ["email", "order_id"],
            "additionalProperties": False
        },
        "strict": True
    },
    {
        "type": "function",
        "name": "request_refund",
        "description": (
            "Инициирует оформление возврата денежных средств. "
            "Используй только при явной просьбе пользователя "
            "оформить возврат. "
            "Инструмент самостоятельно проверяет условия "
            "и запрашивает подтверждение человека. "
            "Для вопросов о возможности возврата "
            "используй check_refund."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "email": {
                    "type": "string",
                    "description": "Email покупателя"
                },
                "order_id": {
                    "type": "string",
                    "description": "Номер заказа, например A-107"
                }
            },
            "required": ["email", "order_id"],
            "additionalProperties": False
        },
        "strict": True
    },
    {
        "type": "function",
        "name": "issue_certificate",
        "description": (
            "Выдаёт сертификат о прохождении курса. "
            "Используй, когда пользователь явно просит "
            "выдать или оформить сертификат. "
            "Инструмент самостоятельно проверяет условия выдачи. "
            "Если сертификат уже существует, возвращает дату выдачи. "
            "Не используй для общих вопросов об условиях получения сертификата."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "email": {
                    "type": "string",
                    "description": "Email покупателя"
                },
                "order_id": {
                    "type": "string",
                    "description": "Номер заказа, например A-105"
                }
            },
            "required": ["email", "order_id"],
            "additionalProperties": False
        },
        "strict": True
    }
]

AVAILABLE_FUNCTIONS = {
    "get_orders": get_orders,
    "check_refund": check_refund,
    "request_refund": request_refund,
    "issue_certificate": issue_certificate,
    "search_documents": search_documents
}