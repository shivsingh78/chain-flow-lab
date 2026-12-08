from __future__ import annotations

from pathlib import Path
from typing import Annotated, TypedDict

from dotenv import load_dotenv
from langchain_core.messages import BaseMessage, SystemMessage, HumanMessage
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition
from langgraph.checkpoint.memory import MemorySaver

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

from src.config import (
    LLM_PROVIDER, OLLAMA_BASE_URL, OLLAMA_MODEL, OPENAI_MODEL,
    BEDROCK_MODEL_ID, AWS_REGION,
)
from src.agent_tools import FDE_TOOLS, write_audit_log, set_session_id

SYSTEM_PROMPT = (ROOT / "src" / "prompts" / "system_prompt.txt").read_text(encoding="utf-8")


class AgentState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]


def make_llm():
    if LLM_PROVIDER == "OLLAMA":
        from langchain_ollama import ChatOllama
        return ChatOllama(
            model=OLLAMA_MODEL,
            base_url=OLLAMA_BASE_URL,
            temperature=0,
        )
    if LLM_PROVIDER == "OPENAI":
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(model=OPENAI_MODEL, temperature=0)
    if LLM_PROVIDER == "BEDROCK":
        if not BEDROCK_MODEL_ID:
            raise RuntimeError("Set BEDROCK_MODEL_ID in .env and configure AWS credentials/EC2 instance role.")
        from langchain_aws import ChatBedrockConverse
        return ChatBedrockConverse(
            model=BEDROCK_MODEL_ID,
            region_name=AWS_REGION,
            temperature=0,
        )
    raise ValueError("LLM_PROVIDER must be OLLAMA, OPENAI or BEDROCK")


llm = make_llm()
llm_with_tools = llm.bind_tools(FDE_TOOLS)


def assistant_node(state: AgentState):
    messages = [SystemMessage(content=SYSTEM_PROMPT), *state["messages"]]
    response = llm_with_tools.invoke(messages)
    return {"messages": [response]}


builder = StateGraph(AgentState)
builder.add_node("assistant", assistant_node)
builder.add_node("tools", ToolNode(FDE_TOOLS))
builder.add_edge(START, "assistant")
builder.add_conditional_edges("assistant", tools_condition, {"tools": "tools", "__end__": END})
builder.add_edge("tools", "assistant")
# MemorySaver is for a single-process learning POC only. Use a durable shared checkpointer for production.
fde_agent = builder.compile(checkpointer=MemorySaver())


def ask(question: str, thread_id: str = "cold-chain-learning-session") -> str:
    set_session_id(thread_id)
    write_audit_log(thread_id, "user_input", "CHAT_MESSAGE", "user_question_received")
    config = {"configurable": {"thread_id": thread_id}, "recursion_limit": 12}
    result = fde_agent.invoke({"messages": [HumanMessage(content=question)]}, config=config)
    answer = result["messages"][-1].content
    if isinstance(answer, list):
        answer = "\n".join(str(item) for item in answer)
    write_audit_log(thread_id, "assistant_final", "LLM_RESPONSE", str(answer))
    return str(answer)


if __name__ == "__main__":
    print("Cold Chain FDE Orchestrator. Type 'exit' to stop.")
    print(f"LLM provider: {LLM_PROVIDER}")
    thread = "cli-learning-session"
    while True:
        question = input("\nDispatcher > ").strip()
        if question.lower() in {"exit", "quit"}:
            break
        if question:
            try:
                print("\nFDE Assistant >", ask(question, thread))
            except Exception as exc:
                print(f"Agent error: {type(exc).__name__}: {exc}")
