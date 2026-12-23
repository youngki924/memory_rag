from contextlib import contextmanager
import os
from collections.abc import Iterator

from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.checkpoint.postgres import PostgresSaver

from agent.database import database_uri
from agent.retrieval import retrieve_chunks
from agent.state import AgentState


def build_graph(checkpointer: object | None = None):
    """Build a conversation graph with per-thread checkpointed message history.

    The default in-memory checkpointer is suitable for local development. Pass a
    persistent LangGraph checkpointer when state must survive process restarts.
    """
    model = ChatGoogleGenerativeAI(
        model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
        google_api_key=os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY"),
    )

    def respond(state: AgentState) -> dict[str, list[BaseMessage]]:
        question = next(
            (message.content for message in reversed(state["messages"])
             if isinstance(message, HumanMessage) and isinstance(message.content, str)),
            "",
        )
        chunks = retrieve_chunks(question)
        if chunks:
            context = "\n\n".join(
                f"Source: {chunk['document_name']}\n{chunk['content']}" for chunk in chunks
            )
            retrieval_note = (
                "Use the retrieved document passages as the source of truth for questions "
                "about the user's documents. Answer from them and cite each relevant filename. "
                "If they do not contain the answer, say so clearly instead of guessing. "
                "For casual conversation or clearly general questions, answer normally."
            )
        else:
            context = "No document passages were retrieved for this question."
            retrieval_note = (
                "For questions about the user's documents, use only retrieved passages. "
                "When no relevant passages were retrieved, say the documents do not provide "
                "an answer. For casual conversation or clearly general questions, answer normally."
            )
        system_message = SystemMessage(
            content=f"{retrieval_note}\n\nRetrieved passages:\n{context}"
        )
        answer = model.invoke([system_message, *state["messages"]])
        return {"messages": [answer]}

    builder = StateGraph(AgentState)
    builder.add_node("respond", respond)
    builder.add_edge(START, "respond")
    builder.add_edge("respond", END)
    return builder.compile(checkpointer=checkpointer if checkpointer is not None else InMemorySaver())


@contextmanager
def postgres_graph() -> Iterator[object]:
    """Open the PostgreSQL checkpointer and yield a persistent conversation graph."""
    with PostgresSaver.from_conn_string(database_uri()) as checkpointer:
        checkpointer.setup()
        yield build_graph(checkpointer)
