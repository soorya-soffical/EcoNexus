"""Grounded semantic retrieval, domain-specific evidence routing, and citation validation."""

from typing import Any

from app.config import settings
from app.rag.embeddings import EXPECTED_EMBEDDING_DIM, generate_embeddings
from app.rag.llm import generate_chat_completion
from app.rag.vector_store import search_similar_chunks

DOMAIN_QUERY_HINTS: dict[str, str] = {
    "compute": "server CPU GPU utilization workload consolidation virtualization",
    "energy": "data center PUE power energy efficiency UPS cooling electricity",
    "water": "water usage effectiveness WUE evaporative cooling consumption",
    "carbon": "Scope 2 carbon emissions CUE renewable energy grid intensity",
    "thermal": "chilled water cooling temperature liquid cooling waste heat recovery",
    "community": "district heating waste heat reuse community heat export",
}

RAG_SYSTEM_PROMPT = """You are EcoNexus AI, a sustainability and data center engineering assistant.
Answer the user's question using ONLY the retrieved evidence passages below.
Rules:
1. Every factual claim must cite its source inline as [Source: <doc_name>, Page <page_number>].
2. Do NOT invent numbers, document names, page numbers, or quotations not present in the retrieved passages.
3. Retrieval similarity score only measures text relevance, not factual proof.
4. If the retrieved passages do not contain enough information to answer, state clearly what is missing."""


async def retrieve_and_answer(
    query: str,
    top_k: int = 5,
    doc_id: str | None = None,
) -> dict[str, Any]:
    """Embed query, retrieve top-k chunks from ChromaDB, and generate a grounded answer."""
    query_embeddings = await generate_embeddings([query])
    matches = search_similar_chunks(
        query_embedding=query_embeddings[0],
        top_k=top_k,
        doc_id=doc_id,
    )

    if not matches:
        return {
            "query": query,
            "answer": (
                "No relevant passages were found in the indexed knowledge base. "
                "Please upload sustainability PDF documents first."
            ),
            "embedding_model": settings.ollama_embed_model,
            "embedding_dimension": EXPECTED_EMBEDDING_DIM,
            "retrieved_chunks": [],
        }

    evidence_blocks = []
    for idx, chunk in enumerate(matches, start=1):
        evidence_blocks.append(
            f"[{idx}] [Source: {chunk['doc_name']}, Page {chunk['page_number']}] "
            f"(Chunk ID: {chunk['chunk_id']}, Similarity: {chunk['score']})\n{chunk['text']}"
        )

    user_prompt = (
        f"Question: {query}\n\n"
        f"Retrieved Evidence Passages:\n"
        + "\n\n".join(evidence_blocks)
        + "\n\nProvide a concise, grounded answer with inline [Source: <doc_name>, Page <page_number>] citations."
    )

    answer = await generate_chat_completion(
        system_prompt=RAG_SYSTEM_PROMPT,
        user_prompt=user_prompt,
    )

    return {
        "query": query,
        "answer": answer,
        "embedding_model": settings.ollama_embed_model,
        "embedding_dimension": EXPECTED_EMBEDDING_DIM,
        "retrieved_chunks": matches,
    }


async def retrieve_domain_evidence(
    prompt: str,
    selected_domains: list[str],
    top_k_per_domain: int = 3,
) -> tuple[list[dict[str, Any]], dict[str, list[dict[str, Any]]]]:
    """Retrieve structured, provenance-preserved RAG passages per specialist domain."""
    domains = selected_domains or ["energy"]
    queries = [prompt] + [
        f"{prompt} {DOMAIN_QUERY_HINTS.get(d, d)}" for d in domains
    ]
    embeddings = await generate_embeddings(queries)

    by_chunk_id: dict[str, dict[str, Any]] = {}
    domain_evidence: dict[str, list[dict[str, Any]]] = {}

    # Index 0 is global prompt; indices 1..N correspond to domains
    global_matches = search_similar_chunks(query_embedding=embeddings[0], top_k=5)
    for m in global_matches:
        cid = m["chunk_id"]
        by_chunk_id[cid] = {
            **m,
            "source_type": "RAG_KNOWLEDGE_BASE",
            "requested_by_domains": [],
        }

    for idx, domain in enumerate(domains, start=1):
        matches = search_similar_chunks(
            query_embedding=embeddings[idx],
            top_k=top_k_per_domain,
        )
        domain_list: list[dict[str, Any]] = []
        for m in matches:
            cid = m["chunk_id"]
            if cid not in by_chunk_id:
                by_chunk_id[cid] = {
                    **m,
                    "source_type": "RAG_KNOWLEDGE_BASE",
                    "requested_by_domains": [domain],
                }
            else:
                if domain not in by_chunk_id[cid]["requested_by_domains"]:
                    by_chunk_id[cid]["requested_by_domains"].append(domain)
            domain_list.append(
                {
                    **m,
                    "source_type": "RAG_KNOWLEDGE_BASE",
                    "requested_by_domain": domain,
                }
            )
        domain_evidence[domain] = domain_list

    all_passages = sorted(
        by_chunk_id.values(),
        key=lambda x: x["score"],
        reverse=True,
    )
    return all_passages, domain_evidence


def validate_citations(
    cited_items: list[dict[str, Any]],
    retrieved_chunks: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Validate candidate citations against actual retrieved ChromaDB chunks.

    Returns (valid_citations, rejected_citations).
    """
    valid_by_id = {c["chunk_id"]: c for c in retrieved_chunks if c.get("chunk_id")}
    valid_doc_pages = {
        (c.get("doc_name"), c.get("page_number")): c for c in retrieved_chunks
    }

    valid: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []

    for item in cited_items:
        cid = item.get("chunk_id")
        doc_name = item.get("doc_name")
        page = item.get("page_number")

        if cid and cid in valid_by_id:
            src = valid_by_id[cid]
            valid.append(
                {
                    "chunk_id": src["chunk_id"],
                    "doc_name": src["doc_name"],
                    "page_number": src["page_number"],
                    "score": src["score"],
                    "text": src["text"],
                }
            )
        elif (doc_name, page) in valid_doc_pages:
            src = valid_doc_pages[(doc_name, page)]
            valid.append(
                {
                    "chunk_id": src["chunk_id"],
                    "doc_name": src["doc_name"],
                    "page_number": src["page_number"],
                    "score": src["score"],
                    "text": src["text"],
                }
            )
        else:
            rejected.append(item)

    return valid, rejected
