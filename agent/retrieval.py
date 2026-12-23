"""Semantic search over PDF chunks stored in PostgreSQL with pgvector."""

import os

import psycopg
from langchain_google_genai import GoogleGenerativeAIEmbeddings

from agent.database import database_uri


def retrieve_chunks(query: str, limit: int = 5) -> list[dict[str, str]]:
    """Return the most similar document chunks for a user query."""
    if not query.strip():
        return []
    if limit < 1:
        raise ValueError("limit must be positive")

    embeddings = GoogleGenerativeAIEmbeddings(
        model=os.getenv("GEMINI_EMBEDDING_MODEL", "models/gemini-embedding-001"),
        output_dimensionality=768,
        task_type="RETRIEVAL_QUERY",
    )
    vector = embeddings.embed_query(query)
    vector_literal = "[" + ",".join(str(value) for value in vector) + "]"

    with psycopg.connect(database_uri()) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT document_name, content
                FROM document_chunks
                WHERE embedding IS NOT NULL
                ORDER BY embedding <=> %s::vector
                LIMIT %s
                """,
                (vector_literal, limit),
            )
            return [
                {"document_name": name or "Unknown document", "content": content or ""}
                for name, content in cursor.fetchall()
            ]
