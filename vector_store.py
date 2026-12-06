from typing import Dict, List
import chromadb
from google import genai
from config import settings


class PubMedVectorStore:
    def __init__(self) -> None:
        self.client = genai.Client(api_key=settings.gemini_api_key)
        self.chroma_client = chromadb.PersistentClient(path=settings.chroma_persist_dir)
        self.collection = self.chroma_client.get_or_create_collection(
            name=settings.collection_name,
            metadata={"hnsw:space": "cosine"},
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

    def search(self, query_en: str, top_k: int = 5) -> List[Dict]:
        if self.collection.count() == 0:
            return []
        query_embedding = self._embed_texts([query_en])[0]
        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=min(top_k, self.collection.count()),
            include=["documents", "metadatas", "distances"],
        )

        retrieved: List[Dict] = []
        docs = results.get("documents", [[]])[0]
        metas = results.get("metadatas", [[]])[0]
        dists = results.get("distances", [[]])[0]

        for doc, meta, dist in zip(docs, metas, dists):
            similarity = round(max(0.0, 1.0 - float(dist)), 4)
            retrieved.append(
                {
                    "text": doc,
                    "metadata": meta,
                    "similarity": similarity,
                }
            )
        return retrieved
