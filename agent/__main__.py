"""Interactive command-line entry point for the document RAG agent."""

import argparse
import os
from uuid import uuid4

from langchain_core.messages import HumanMessage

from agent import postgres_graph


def format_content(content: object) -> str:
    """Format text and text-block message content for terminal display."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = [
            item["text"]
            for item in content
            if isinstance(item, dict) and isinstance(item.get("text"), str)
        ]
        return "\n".join(parts) if parts else str(content)
    return str(content)


def main() -> None:
    parser = argparse.ArgumentParser(description="Chat with your PDF knowledge base.")
    parser.add_argument(
        "--thread-id",
        default=os.getenv("THREAD_ID") or str(uuid4()),
        help="Conversation ID to resume; defaults to a new conversation.",
    )
    args = parser.parse_args()
    config = {"configurable": {"thread_id": args.thread_id}}

    print("Ask questions about your documents. Type 'exit' or 'quit' to finish.")
    print(f"Conversation ID: {args.thread_id}")

    with postgres_graph() as graph:
        while True:
            try:
                question = input("\nYou: ").strip()
            except (EOFError, KeyboardInterrupt):
                print("\nGoodbye.")
                break

            if question.lower() in {"exit", "quit"}:
                print("Goodbye.")
                break
            if not question:
                continue

            result = graph.invoke(
                {"messages": [HumanMessage(content=question)]},
                config,
            )
            print(f"\nAgent: {format_content(result['messages'][-1].content)}")


if __name__ == "__main__":
    main()
