import re
from pathlib import Path
import numpy as np

from openai import OpenAI
from dotenv import load_dotenv

SHOP_DIR = Path(__file__).resolve().parents[1] / "shop"
load_dotenv(SHOP_DIR.parent / ".env")

client = OpenAI()

EMBEDDING_MODEL = "text-embedding-3-small"
INDEX_PATH = SHOP_DIR / "rag_index.npz"


def embed(texts: list[str]) -> tuple[np.ndarray, int]:
    response = client.embeddings.create(
        model=EMBEDDING_MODEL,
        input=texts,
        encoding_format="float"
    )

    items = sorted(response.data, key=lambda item: item.index)

    vectors = np.array(
        [item.embedding for item in items],
        dtype=np.float32
    )

    vectors /= np.linalg.norm(
        vectors,
        axis=1,
        keepdims=True
    )

    return vectors, response.usage.total_tokens

def get_index(chunks: list[dict]) -> np.ndarray:
    texts = [chunk["text"] for chunk in chunks]

    if INDEX_PATH.exists():
        with np.load(INDEX_PATH, allow_pickle=False) as data:

            if (
                data["model"].item() == EMBEDDING_MODEL
                and data["texts"].tolist() == texts
            ):
                print("Индекс загружен с диска")
                return data["vectors"]

    vectors, tokens = embed(texts)

    np.savez_compressed(
        INDEX_PATH,
        model=EMBEDDING_MODEL,
        texts=texts,
        vectors=vectors
    )

    print(f"Индекс создан. Токенов на индексацию: {tokens}")

    return vectors

def split_document(path: Path) -> list[dict]:
    text = path.read_text(encoding="utf-8-sig")

    intro, *sections = re.split(
        r"^##[ \t]+",
        text,
        flags=re.MULTILINE
    )

    chunks = []

    for section in sections:
        title, _, body = section.partition("\n")

        title = title.strip()
        body = body.strip()

        if not title or not body:
            raise ValueError(
                f"Пустой раздел в {path.name}: {title!r}"
            )

        content = f"{title}\n{body}"

        if path.name == "rules.md":
            content = f"{intro.strip()}\n\n{content}"

        chunks.append({
            "source": path.name,
            "title": title,
            "text": content
        })

    return chunks


def load_chunks() -> list[dict]:
    return (
        split_document(SHOP_DIR / "rules.md")
        + split_document(SHOP_DIR / "courses.md")
    )

def search_documents(query: str) -> dict:
    query = query.strip()

    if not query:
        return {
            "error": "Пустой запрос",
            "documents": [],
            "embedding_tokens": 0
        }

    chunks = load_chunks()
    vectors = get_index(chunks)

    query_vectors, tokens = embed([query])

    scores = vectors @ query_vectors[0]

    top_indices = np.argsort(-scores)[:3]

    documents = [
        {
            **chunks[i],
            "ref": f"S{int(i) + 1}",
            "score": round(float(scores[i]), 4)
        }
        for i in top_indices
    ]

    return {
        "documents": documents,
        "embedding_tokens": tokens
    }
