from __future__ import annotations

import json
import os
import urllib.parse
from contextvars import ContextVar
from functools import lru_cache
from typing import Any

import requests
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from langchain_core.tools import tool
import sqlglot
from sqlglot import exp

SESSION_ID: ContextVar[str] = ContextVar("fde_session_id", default="unknown-session")


def set_session_id(session_id: str) -> None:
    SESSION_ID.set(session_id[:128])


def _current_session_id() -> str:
    return SESSION_ID.get()


from src.config import (
    SQL_SERVER_HOST, SQL_SERVER_PORT, SQL_DATABASE, SQL_AGENT_USER, SQL_AGENT_PASSWORD,
    SQL_ENCRYPT, SQL_TRUST_SERVER_CERTIFICATE,
    PINECONE_API_KEY, PINECONE_INDEX_NAME, PINECONE_NAMESPACE, EMBEDDINGS_PROVIDER,
    LOCAL_EMBEDDING_MODEL, OPENAI_API_KEY,
)


def _build_agent_engine() -> Engine:
    if not SQL_AGENT_PASSWORD:
        raise RuntimeError("SQL_AGENT_PASSWORD is missing. Configure .env after Phase 2.")
    odbc = (
        "DRIVER={ODBC Driver 18 for SQL Server};"
        f"SERVER={SQL_SERVER_HOST},{SQL_SERVER_PORT};DATABASE={SQL_DATABASE};"
        f"UID={SQL_AGENT_USER};PWD={SQL_AGENT_PASSWORD};"
        f"Encrypt={SQL_ENCRYPT};TrustServerCertificate={SQL_TRUST_SERVER_CERTIFICATE};"
        "Connection Timeout=15;"
    )
    return create_engine(
        "mssql+pyodbc:///?odbc_connect=" + urllib.parse.quote_plus(odbc),
        pool_pre_ping=True,
        pool_recycle=1800,
    )


@lru_cache(maxsize=1)
def get_sql_engine() -> Engine:
    return _build_agent_engine()


def write_audit_log(session_id: str, node_name: str, tool_name: str, content: str) -> None:
    """Append audit metadata. Requires Phase 4's INSERT-only audit permission."""
    try:
        with get_sql_engine().begin() as conn:
            conn.execute(
                text("""
                    INSERT INTO FDE_VIEWS.AgentAuditLog
                        (SessionID, NodeExecuted, ToolName, Content)
                    VALUES (:session_id, :node_name, :tool_name, :content)
                """),
                {
                    "session_id": session_id[:128],
                    "node_name": node_name[:80],
                    "tool_name": tool_name[:120],
                    # Keep this concise; do not store secrets or full sensitive payloads.
                    "content": content[:12000],
                },
            )
    except Exception as exc:
        # Audit failures are visible in server logs; do not silently pretend the write succeeded.
        print(f"AUDIT_WRITE_FAILED: {type(exc).__name__}: {exc}")


def _validate_select(sql_query: str) -> str:
    """Validate one read-only SELECT against the single approved FDE view."""
    statements = sqlglot.parse(sql_query, read="tsql")
    if len(statements) != 1 or statements[0] is None:
        raise ValueError("Exactly one SQL statement is permitted.")
    statement = statements[0]
    if not isinstance(statement, exp.Select):
        raise ValueError("Only a SELECT query is permitted.")
    if statement.find(exp.Into) is not None:
        raise ValueError("SELECT INTO is not permitted.")
    tables = list(statement.find_all(exp.Table))
    if not tables:
        raise ValueError("The query must read from the approved FDE view.")
    allowed = {("FDE_VIEWS", "VW_ACTIVE_FLEET")}
    for table in tables:
        schema = (table.db or "").upper()
        name = (table.name or "").upper()
        if (schema, name) not in allowed:
            raise ValueError("Only FDE_VIEWS.VW_ACTIVE_FLEET may be queried by this tool.")
    return statement.sql(dialect="tsql")


@tool
def query_telemetry_db(sql_query: str) -> str:
    """Run one validated read-only T-SQL SELECT against FDE_VIEWS.VW_ACTIVE_FLEET. Use TOP for bounded detail queries."""
    try:
        safe_sql = _validate_select(sql_query)
        with get_sql_engine().connect() as conn:
            conn.exec_driver_sql("SET LOCK_TIMEOUT 5000")
            result = conn.execute(text(safe_sql))
            columns = list(result.keys())
            rows = result.fetchmany(100)
        if not rows:
            output = "No records matched the query criteria."
        else:
            payload = [dict(zip(columns, row)) for row in rows]
            output = json.dumps(payload, default=str, ensure_ascii=False)
        write_audit_log(_current_session_id(), "tool", "query_telemetry_db", f"rows_returned<={len(rows)}")
        return output
    except Exception as exc:
        write_audit_log(_current_session_id(), "tool_error", "query_telemetry_db", type(exc).__name__)
        return f"SQL tool rejected or failed: {type(exc).__name__}. Check the server log for diagnostic details."


@tool
def fetch_corridor_conditions(latitude: float, longitude: float) -> str:
    """Fetch current weather at a truck GPS coordinate using the Open-Meteo current conditions API."""
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        return "Invalid GPS coordinates."
    try:
        response = requests.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": latitude,
                "longitude": longitude,
                "current": "temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m",
                "timezone": "auto",
            },
            timeout=8,
        )
        response.raise_for_status()
        payload: dict[str, Any] = response.json()
        current = payload.get("current", {})
        result = {
            "latitude": latitude,
            "longitude": longitude,
            "timezone": payload.get("timezone"),
            "observed_at": current.get("time"),
            "temperature_c": current.get("temperature_2m"),
            "relative_humidity_percent": current.get("relative_humidity_2m"),
            "precipitation_mm": current.get("precipitation"),
            "wind_speed_kmh": current.get("wind_speed_10m"),
            "source": "Open-Meteo",
            "note": "Current weather only; not a historical observation or certified road-risk assessment.",
        }
        write_audit_log(_current_session_id(), "tool", "fetch_corridor_conditions", "weather_lookup_completed")
        return json.dumps(result, ensure_ascii=False)
    except Exception as exc:
        write_audit_log(_current_session_id(), "tool_error", "fetch_corridor_conditions", type(exc).__name__)
        return f"Weather lookup failed: {type(exc).__name__}. Do not infer weather when this tool fails."


@lru_cache(maxsize=1)
def _get_sop_retriever():
    if not PINECONE_API_KEY:
        raise RuntimeError("PINECONE_API_KEY is missing; complete Phase 1 first.")
    if EMBEDDINGS_PROVIDER == "OPENAI":
        if not OPENAI_API_KEY:
            raise RuntimeError("OPENAI_API_KEY is required for OpenAI embeddings.")
        from langchain_openai import OpenAIEmbeddings
        embeddings = OpenAIEmbeddings(model="text-embedding-3-small")
    else:
        from langchain_huggingface import HuggingFaceEmbeddings
        embeddings = HuggingFaceEmbeddings(
            model_name=LOCAL_EMBEDDING_MODEL,
            model_kwargs={"device": "cpu"},
        )
    from langchain_pinecone import PineconeVectorStore
    vector_store = PineconeVectorStore.from_existing_index(
        index_name=PINECONE_INDEX_NAME,
        embedding=embeddings,
        namespace=PINECONE_NAMESPACE,
    )
    return vector_store.as_retriever(search_kwargs={"k": 3})


@tool
def search_compliance_sop(query: str) -> str:
    """Search ingested company cold-chain SOP PDF/DOCX chunks. Use for specific thresholds, escalation rules and corrective actions."""
    try:
        docs = _get_sop_retriever().invoke(query)
        if not docs:
            return "No matching SOP passages were retrieved. Do not invent a company policy."
        chunks = []
        for doc in docs:
            source = doc.metadata.get("source_file", "Unknown SOP")
            page = doc.metadata.get("page_number", "n/a")
            chunks.append(f"[Source: {source}; page: {page}]\n{doc.page_content}")
        write_audit_log(_current_session_id(), "tool", "search_compliance_sop", f"chunks_returned={len(docs)}")
        return "\n\n---\n\n".join(chunks)
    except Exception as exc:
        write_audit_log(_current_session_id(), "tool_error", "search_compliance_sop", type(exc).__name__)
        return f"SOP retrieval failed: {type(exc).__name__}. Do not invent a company policy."


FDE_TOOLS = [query_telemetry_db, fetch_corridor_conditions, search_compliance_sop]


if __name__ == "__main__":
    print("Tools loaded:", [tool.name for tool in FDE_TOOLS])
    print("SQL validation smoke test:")
    for candidate in [
        "SELECT TOP (2) [Timestamp], [Current_Temperature_C] FROM [FDE_VIEWS].[VW_ACTIVE_FLEET]",
        "DELETE FROM dbo.TBL_SC_FLEET_HIST_RAW",
        "SELECT * FROM dbo.TBL_SC_FLEET_HIST_RAW",
        "SELECT 1; DROP TABLE dbo.TBL_SC_FLEET_HIST_RAW",
    ]:
        try:
            print("ALLOW:", _validate_select(candidate))
        except Exception as exc:
            print("BLOCK:", candidate, "->", exc)
