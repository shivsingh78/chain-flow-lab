from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_ROOT / ".env")


def env(name: str, default: str | None = None) -> str | None:
    value = os.getenv(name, default)
    return value.strip() if isinstance(value, str) else value


SQL_SERVER_HOST = env("SQL_SERVER_HOST", "127.0.0.1")
SQL_SERVER_PORT = env("SQL_SERVER_PORT", "1433")
SQL_DATABASE = env("SQL_DATABASE", "ColdChainDemo")
SQL_ENCRYPT = env("SQL_ENCRYPT", "yes")
SQL_TRUST_SERVER_CERTIFICATE = env("SQL_TRUST_SERVER_CERTIFICATE", "yes")
SQL_ADMIN_USER = env("SQL_ADMIN_USER", "sa")
SQL_ADMIN_PASSWORD = env("SQL_ADMIN_PASSWORD")
SQL_AGENT_USER = env("SQL_AGENT_USER", "USR_FDE_RO")
SQL_AGENT_PASSWORD = env("SQL_AGENT_PASSWORD")

PINECONE_API_KEY = env("PINECONE_API_KEY")
PINECONE_INDEX_NAME = env("PINECONE_INDEX_NAME", "fde-sop-index-local")
PINECONE_NAMESPACE = env("PINECONE_NAMESPACE", "cold-chain-demo")
PINECONE_CLOUD = env("PINECONE_CLOUD", "aws")
PINECONE_REGION = env("PINECONE_REGION", "us-east-1")
EMBEDDINGS_PROVIDER = env("EMBEDDINGS_PROVIDER", "LOCAL").upper()
LOCAL_EMBEDDING_MODEL = env("LOCAL_EMBEDDING_MODEL", "BAAI/bge-m3")
OPENAI_API_KEY = env("OPENAI_API_KEY")

LLM_PROVIDER = env("LLM_PROVIDER", "OLLAMA").upper()
OLLAMA_BASE_URL = env("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
OLLAMA_MODEL = env("OLLAMA_MODEL", "qwen2.5:3b")
OPENAI_MODEL = env("OPENAI_MODEL", "gpt-4o-mini")
BEDROCK_MODEL_ID = env("BEDROCK_MODEL_ID")
AWS_REGION = env("AWS_REGION", "ap-south-1")

DATASET_PATH = Path(env("DATASET_PATH", "data/source/dynamic_supply_chain_logistics_dataset.csv"))
if not DATASET_PATH.is_absolute():
    DATASET_PATH = PROJECT_ROOT / DATASET_PATH

POLICY_DIR = PROJECT_ROOT / "data" / "policy"
CACHE_DIR = PROJECT_ROOT / "data" / "cache"
