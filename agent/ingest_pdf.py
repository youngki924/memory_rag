"""Load, chunk, embed, and store a PDF in PostgreSQL's document_chunks table."""

import argparse
import os
from pathlib import Path

import psycopg
from langchain_community.document_loaders import PyPDFLoader
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

from agent.database import database_uri


def ingest_pdf(pdf_path: str | Path) -> int:
    """Ingest a PDF and return the number of chunks inserted."""
    path = Path(pdf_path).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(f"PDF not found: {path}")
    if path.suffix.lower() != ".pdf":
        raise ValueError(f"Expected a PDF file: {path}")

    loader = PyPDFLoader(str(path))
    documents = loader.load()
    splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
    chunks = splitter.split_documents(documents)
    if not chunks:
        raise ValueError(f"No extractable text found in PDF: {path}")

    embeddings = GoogleGenerativeAIEmbeddings(
        model=os.getenv("GEMINI_EMBEDDING_MODEL", "models/gemini-embedding-001"),
        output_dimensionality=768,
        task_type="RETRIEVAL_DOCUMENT",
    )
    vectors = embeddings.embed_documents([chunk.page_content for chunk in chunks])
    if len(vectors) != len(chunks) or any(len(vector) != 768 for vector in vectors):
        raise ValueError("The embedding model must return one 768-dimensional vector per chunk.")

    rows = [
        (
            path.name,
            chunk.page_content,
            "[" + ",".join(str(value) for value in vector) + "]",
        )
        for chunk, vector in zip(chunks, vectors, strict=True)
    ]

    with psycopg.connect(database_uri()) as connection:
        with connection.cursor() as cursor:
            cursor.executemany(
                """
                INSERT INTO document_chunks (document_name, content, embedding)
                VALUES (%s, %s, %s::vector)
                """,
                rows,
            )

    return len(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest a PDF into the PostgreSQL vector table.")
    parser.add_argument("pdf", type=Path, help="Path to a PDF file")
    args = parser.parse_args()

    count = ingest_pdf(args.pdf)
    print(f"Inserted {count} chunks from {args.pdf.name} into document_chunks.")


if __name__ == "__main__":
    main()
