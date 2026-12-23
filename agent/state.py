from typing import Annotated, TypedDict

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages


class AgentState(TypedDict):
    """Conversation state; new messages are appended to the existing history."""

    messages: Annotated[list[BaseMessage], add_messages]
