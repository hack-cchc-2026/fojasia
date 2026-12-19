"""Bounded CN-00 tasks with the existing proposal policy and browser service."""

from collections.abc import Callable
from datetime import datetime
from typing import Literal, TypedDict

from langgraph.graph import END, START, StateGraph

from .workflow_plan import prepare_plan


Task = Literal["proposal", "source"]


class AgentState(TypedDict, total=False):
    task: Task
    case: dict
    document: dict | None
    at: datetime
    evidence: dict | None
    result: dict


def build_agent(retrieve: Callable, read_source: Callable) -> Callable:
    def retrieve_document(state: AgentState):
        return {"evidence": retrieve(state["case"])}

    def proposal(state: AgentState):
        return {"result": prepare_plan(state["case"], state["document"], state.get("evidence"), now=state.get("at"))}

    def source(_state: AgentState):
        return {"result": read_source()}

    def entry(state: AgentState):
        if state["task"] == "source":
            return "source"
        return "retrieve" if state["document"] else "proposal"

    graph = StateGraph(AgentState)
    graph.add_node("retrieve", retrieve_document)
    graph.add_node("proposal", proposal)
    graph.add_node("source", source)
    graph.add_conditional_edges(START, entry, {"retrieve": "retrieve", "proposal": "proposal", "source": "source"})
    graph.add_edge("retrieve", "proposal")
    graph.add_edge("proposal", END)
    graph.add_edge("source", END)
    compiled = graph.compile()

    def run(task: Task, *, case: dict, document: dict | None = None, at: datetime | None = None) -> dict:
        state = {"task": task, "case": case, "document": document}
        if at is not None:
            state["at"] = at
        return compiled.invoke(state)["result"]

    return run
