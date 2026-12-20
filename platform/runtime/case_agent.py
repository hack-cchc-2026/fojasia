"""Bounded CN-00 tasks with the existing proposal policy and browser service."""

from collections.abc import Callable
from datetime import datetime
from typing import Literal, TypedDict

from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context

from .workflow_plan import prepare_plan


Task = Literal["proposal", "source", "assessment", "assessment_certificate", "tgr", "cbr"]


class AgentState(TypedDict, total=False):
    task: Task
    case: dict
    document: dict | None
    parcel: dict
    at: datetime
    evidence: dict | None
    result: dict
    progress: Callable


def build_agent(retrieve: Callable, read_source: Callable, read_assessment: Callable | None = None, *,
                read_tgr: Callable | None = None, read_cbr: Callable | None = None) -> Callable:
    def retrieve_document(state: AgentState):
        return {"evidence": retrieve(state["case"])}

    def proposal(state: AgentState):
        return {"result": prepare_plan(state["case"], state["document"], state.get("evidence"), now=state.get("at"))}

    def source(_state: AgentState):
        return {"result": read_source()}

    def assessment(state: AgentState):
        if read_assessment is None:
            raise ValueError("Consulta predial no configurada")
        if state["task"] == "assessment_certificate":
            return {"result": read_assessment(state["parcel"], state["progress"], certificate=True)}
        if "progress" in state:
            return {"result": read_assessment(state["parcel"], state["progress"])}
        return {"result": read_assessment(state["parcel"])}

    def tgr(state: AgentState):
        if read_tgr is None:
            raise ValueError("Consulta de TGR no configurada")
        if "progress" in state:
            return {"result": read_tgr(state["parcel"], state["progress"])}
        return {"result": read_tgr(state["parcel"])}

    def tgr_next_action(state: AgentState):
        result = state["result"]
        if result.get("status") == "manual_required":
            return {"result": result | {"nextAction": "review_official_portal"}}
        if result.get("status") != "ok" or result.get("certificateAvailable") is not True:
            return {}
        if result.get("certificate"):
            action = "download_pdf"
        elif result.get("certificateEmailOffered") is True:
            action = "use_official_email"
        else:
            action = "view_official_certificate"
        return {"result": result | {"nextAction": action}}

    def cbr(state: AgentState):
        if read_cbr is None:
            raise ValueError("Consulta registral no configurada")
        return {"result": read_cbr(state["parcel"], state.get("progress"))}

    def entry(state: AgentState):
        if state["task"] == "assessment_certificate":
            return "assessment"
        if state["task"] in ("source", "assessment", "tgr", "cbr"):
            return state["task"]
        return "retrieve" if state["document"] else "proposal"

    graph = StateGraph(AgentState)
    graph.add_node("retrieve", retrieve_document)
    graph.add_node("proposal", proposal)
    graph.add_node("source", source)
    graph.add_node("assessment", assessment)
    graph.add_node("tgr", tgr)
    graph.add_node("tgr_next_action", tgr_next_action)
    graph.add_node("cbr", cbr)
    graph.add_conditional_edges(START, entry, {name: name for name in ("retrieve", "proposal", "source", "assessment", "tgr", "cbr")})
    graph.add_edge("retrieve", "proposal")
    graph.add_edge("proposal", END)
    graph.add_edge("source", END)
    graph.add_edge("assessment", END)
    graph.add_edge("tgr", "tgr_next_action")
    graph.add_edge("tgr_next_action", END)
    graph.add_edge("cbr", END)
    compiled = graph.compile()

    def run(task: Task, *, case: dict, document: dict | None = None, at: datetime | None = None,
            parcel: dict | None = None, progress: Callable | None = None) -> dict:
        state = {"task": task, "case": case, "document": document}
        if parcel is not None:
            state["parcel"] = parcel
        if at is not None:
            state["at"] = at
        if progress is not None:
            state["progress"] = progress
        with tracing_context(enabled=False):
            return compiled.invoke(state)["result"]

    return run
