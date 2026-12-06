import time
from typing import Dict, List
from google import genai
from google.genai import types
from agents import AgenticPubMedPipeline
from config import settings
from pubmed_client import articles_to_chunks, fetch_pubmed_articles
from vector_store import PubMedVectorStore


class BaselineEvaluator:
    def __init__(self) -> None:
        self.client = genai.Client(api_key=settings.gemini_api_key)
        self.vector_store = PubMedVectorStore()
        self.agentic_pipeline = AgenticPubMedPipeline()

    def run_no_rag(self, question: str) -> Dict:
        t0 = time.perf_counter()
        resp = self.client.models.generate_content(
            model=settings.gemini_model,
            contents=question,
            config=types.GenerateContentConfig(
                system_instruction="Sağlık sorusunu kısa ve bilimsel olarak yanıtla.",
                temperature=0.2,
            ),
        )
        elapsed = round(time.perf_counter() - t0, 2)
        return {"system": "Yalnız LLM (No-RAG)", "latency_sec": elapsed, "answer": resp.text or ""}

    def run_classic_rag(self, question: str, top_k: int = 4) -> Dict:
        t0 = time.perf_counter()
        articles = fetch_pubmed_articles(question, max_results=4)
        if articles:
            self.vector_store.upsert_chunks(articles_to_chunks(articles))
        chunks = self.vector_store.search(question, top_k=top_k)
        context = "\n".join(f"[{c['metadata'].get('pmid')}] {c['text']}" for c in chunks)

        resp = self.client.models.generate_content(
            model=settings.gemini_model,
            contents=f"Soru: {question}\nKaynaklar:\n{context}",
            config=types.GenerateContentConfig(
                system_instruction="Verilen parçalara dayanarak soruyu yanıtla ve [PMID] belirt.",
                temperature=0.2,
            ),
        )
        elapsed = round(time.perf_counter() - t0, 2)
        return {"system": "Klasik RAG", "latency_sec": elapsed, "answer": resp.text or ""}

    def run_agentic_rag(self, question: str) -> Dict:
        t0 = time.perf_counter()
        res = self.agentic_pipeline.run(question)
        elapsed = round(time.perf_counter() - t0, 2)
        return {
            "system": "Önerilen Agentic RAG",
            "latency_sec": elapsed,
            "attempts": res.attempts,
            "faithfulness": res.faithfulness_score,
            "status": res.status,
            "answer": res.response,
        }

    def evaluate_questions(self, questions: List[str]) -> List[Dict]:
        rows: List[Dict] = []
        for q in questions:
            r_no = self.run_no_rag(q)
            r_cl = self.run_classic_rag(q)
            r_ag = self.run_agentic_rag(q)
            rows.append(
                {
                    "Soru": q,
                    "No-RAG Süre (sn)": r_no["latency_sec"],
                    "Klasik RAG Süre (sn)": r_cl["latency_sec"],
                    "Agentic RAG Süre (sn)": r_ag["latency_sec"],
                    "Deneme Turu": r_ag["attempts"],
                    "Kaynak Sadakati": r_ag["faithfulness"],
                    "Durum": r_ag["status"],
                }
            )
        return rows
