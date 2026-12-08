from __future__ import annotations

import hashlib
import json
from pathlib import Path

from dotenv import load_dotenv
from pinecone import Pinecone, ServerlessSpec
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_pinecone import PineconeVectorStore
from pypdf import PdfReader
from docx import Document as DocxDocument

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")


def build_embeddings(provider: str):
    provider = provider.upper()
    if provider == "OPENAI":
        from langchain_openai import OpenAIEmbeddings
        return OpenAIEmbeddings(model="text-embedding-3-small"), 1536
    if provider == "LOCAL":
        from langchain_huggingface import HuggingFaceEmbeddings
        model = __import__("os").getenv("LOCAL_EMBEDDING_MODEL", "BAAI/bge-m3")
        return HuggingFaceEmbeddings(model_name=model, model_kwargs={"device": "cpu"}), 1024
    raise ValueError("EMBEDDINGS_PROVIDER must be LOCAL or OPENAI")


def read_document(path: Path) -> list[Document]:
    ext = path.suffix.lower()
    docs: list[Document] = []
    if ext == ".pdf":
        reader = PdfReader(str(path))
        for page_no, page in enumerate(reader.pages, start=1):
            text = page.extract_text() or ""
            if text.strip():
                docs.append(Document(page_content=text, metadata={"page_number": page_no}))
    elif ext == ".docx":
        doc = DocxDocument(str(path))
        text = "\n".join(p.text for p in doc.paragraphs if p.text.strip())
        if text.strip():
            docs.append(Document(page_content=text, metadata={"page_number": 1}))
        for table_no, table in enumerate(doc.tables, start=1):
            rows = []
            for row in table.rows:
                rows.append(" | ".join(cell.text.strip() for cell in row.cells))
            table_text = "\n".join(rows)
            if table_text.strip():
                docs.append(Document(page_content=table_text, metadata={"table_number": table_no}))
    else:
        return []
    return docs


def main() -> int:
    import os
    api_key = os.getenv("PINECONE_API_KEY")
    if not api_key:
        raise RuntimeError("Missing PINECONE_API_KEY in .env")

    provider = os.getenv("EMBEDDINGS_PROVIDER", "LOCAL").upper()
    index_name = os.getenv("PINECONE_INDEX_NAME", "fde-sop-index-local")
    namespace = os.getenv("PINECONE_NAMESPACE", "cold-chain-demo")
    cloud = os.getenv("PINECONE_CLOUD", "aws")
    region = os.getenv("PINECONE_REGION", "us-east-1")
    policy_dir = ROOT / "data" / "policy"
    policy_dir.mkdir(parents=True, exist_ok=True)

    embeddings, dimension = build_embeddings(provider)
    pc = Pinecone(api_key=api_key)
    existing = pc.list_indexes().names()
    if index_name not in existing:
        pc.create_index(
            name=index_name,
            dimension=dimension,
            metric="cosine",
            spec=ServerlessSpec(cloud=cloud, region=region),
        )
    else:
        actual_dim = pc.describe_index(index_name).dimension
        if actual_dim != dimension:
            raise RuntimeError(
                f"Pinecone index '{index_name}' has dimension {actual_dim}, but the selected embedding model needs {dimension}. "
                "Create a new index name; this script will not delete an existing index automatically."
            )

    index = pc.Index(index_name)
    vector_store = PineconeVectorStore(index=index, embedding=embeddings, namespace=namespace)
    splitter = RecursiveCharacterTextSplitter(chunk_size=650, chunk_overlap=90)

    files = sorted([*policy_dir.glob("*.pdf"), *policy_dir.glob("*.docx")])
    if not files:
        raise RuntimeError(f"No PDF or DOCX SOP files found in {policy_dir}")

    cache_dir = ROOT / "data" / "cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_file = cache_dir / "sop_hashes.json"
    try:
        old_cache = json.loads(cache_file.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        old_cache = {}
    new_cache = {}

    for path in files:
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        new_cache[path.name] = digest
        if old_cache.get(path.name) == digest:
            print(f"Unchanged, skipped: {path.name}")
            continue

        # Replace only this source file's previous vectors in the selected namespace.
        try:
            index.delete(filter={"source_file": {"$eq": path.name}}, namespace=namespace)
        except Exception:
            pass

        pages = read_document(path)
        chunks = splitter.split_documents(pages)
        if not chunks:
            print(f"WARNING: no extractable text: {path.name}")
            continue
        for chunk_no, chunk in enumerate(chunks):
            chunk.metadata.update({
                "source_file": path.name,
                "file_format": path.suffix.lstrip(".").upper(),
                "document_type": "Training SOP",
                "content_sha256": digest,
                "chunk_number": chunk_no,
            })
        ids = [f"{path.stem}-{digest[:12]}-{i}" for i in range(len(chunks))]
        vector_store.add_documents(chunks, ids=ids)
        print(f"Indexed {path.name}: {len(chunks)} chunks")

    cache_file.write_text(json.dumps(new_cache, indent=2), encoding="utf-8")
    print(f"SOP ingestion complete. Index={index_name}, namespace={namespace}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
