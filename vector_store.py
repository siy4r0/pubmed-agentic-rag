from typing import Dict, List, Optional
import chromadb
from google import genai
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential
from config import settings


class PubMedVectorStore:
    def __init__(self, collection_name: Optional[str] = None) -> None:
        self.client = genai.Client(api_key=settings.gemini_api_key)
        self.chroma_client = chromadb.PersistentClient(path=settings.chroma_persist_dir)
        target_collection = collection_name or settings.collection_name
        self.collection = self.chroma_client.get_or_create_collection(
            name=target_collection,
            metadata={"hnsw:space": "cosine"},
        )

    @retry(
        reraise=True,
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=6),
        retry=retry_if_exception_type(Exception),
    )
    def _embed_texts(self, texts: List[str]) -> List[List[float]]:
        if not texts:
            return []
        result = self.client.models.embed_content(
            model=settings.embedding_model,
            contents=texts,
        )
        return [emb.values for emb in result.embeddings]

    def upsert_chunks(self, chunk_records: List[Dict]) -> int:
        if not chunk_records:
            return 0
        ids = [item["id"] for item in chunk_records]
        documents = [item["text"] for item in chunk_records]
        metadatas = [item["metadata"] for item in chunk_records]
        embeddings = self._embed_texts(documents)

        self.collection.upsert(
            ids=ids,
            documents=documents,
            metadatas=metadatas,
            embeddings=embeddings,
        )
        return len(chunk_records)

    def _build_where_filter(self, allowed_pmids: Optional[List[str]]) -> Optional[Dict]:
        if not allowed_pmids:
            return None
        cleaned = [str(p).strip() for p in allowed_pmids if str(p).strip()]
        if not cleaned:
            return None
        if len(cleaned) == 1:
            return {"pmid": cleaned[0]}
        return {"pmid": {"$in": cleaned}}

    def search_single(
        self,
        query_en: str,
        top_k: int = 5,
        allowed_pmids: Optional[List[str]] = None,
        similarity_threshold: float = 0.25,
    ) -> List[Dict]:
        if self.collection.count() == 0 or not query_en.strip():
            return []

        where_filter = self._build_where_filter(allowed_pmids)
        query_embedding = self._embed_texts([query_en])[0]
        n_results = min(max(top_k * 2, top_k), self.collection.count())

        query_kwargs = {
            "query_embeddings": [query_embedding],
            "n_results": n_results,
            "include": ["documents", "metadatas", "distances"],
        }
        if where_filter is not None:
            query_kwargs["where"] = where_filter

        try:
            results = self.collection.query(**query_kwargs)
        except Exception:
            if where_filter is not None:
                return []
            raise

        retrieved: List[Dict] = []
        docs = results.get("documents", [[]])[0]
        metas = results.get("metadatas", [[]])[0]
        dists = results.get("distances", [[]])[0]

        for doc, meta, dist in zip(docs, metas, dists):
            similarity = round(max(0.0, 1.0 - float(dist)), 4)
            if similarity < similarity_threshold:
                continue
            retrieved.append(
                {
                    "text": doc,
                    "content": doc,
                    "metadata": meta,
                    "similarity": similarity,
                }
            )

        retrieved.sort(key=lambda item: item["similarity"], reverse=True)
        return retrieved[:top_k]

    def search_sub_queries(
        self,
        queries: List[str],
        top_k: int = 5,
        allowed_pmids: Optional[List[str]] = None,
        similarity_threshold: float = 0.25,
    ) -> List[Dict]:
        valid_queries = [q.strip() for q in (queries or []) if q and q.strip()]
        if not valid_queries:
            return []

        merged_by_key: Dict[str, Dict] = {}
        for q in valid_queries:
            items = self.search_single(
                query_en=q,
                top_k=top_k,
                allowed_pmids=allowed_pmids,
                similarity_threshold=similarity_threshold,
            )
            for item in items:
                meta = item.get("metadata") or {}
                key = f"{meta.get('pmid', '')}::{item.get('text', '')[:80]}"
                existing = merged_by_key.get(key)
                if existing is None or item["similarity"] > existing["similarity"]:
                    merged_by_key[key] = item

        merged = list(merged_by_key.values())
        merged.sort(key=lambda item: item["similarity"], reverse=True)
        return merged[:top_k]

    def search(
        self,
        query_en: str,
        top_k: int = 5,
        allowed_pmids: Optional[List[str]] = None,
        similarity_threshold: float = 0.25,
    ) -> List[Dict]:
        return self.search_single(
            query_en=query_en,
            top_k=top_k,
            allowed_pmids=allowed_pmids,
            similarity_threshold=similarity_threshold,
        )
