import json
from dataclasses import dataclass, field
from typing import Dict, List
from google import genai
from google.genai import types
from config import settings
from pubmed_client import articles_to_chunks, fetch_pubmed_articles
from safety import NOT_FOUND_MESSAGE, append_disclaimer, check_emergency
from vector_store import PubMedVectorStore


@dataclass
class AgentRunResult:
    response: str
    status: str
    attempts: int
    sub_queries: List[str] = field(default_factory=list)
    mesh_terms: List[str] = field(default_factory=list)
    sources: List[Dict] = field(default_factory=list)
    faithfulness_score: float = 0.0
    verification_notes: List[str] = field(default_factory=list)


class PlannerAgent:
    def __init__(self, client: genai.Client) -> None:
        self.client = client

    def plan(self, user_query: str, feedback: str = "") -> Dict:
        system_prompt = (
            "Sen bir biyomedikal araştırma Planlayıcı Ajanısın. "
            "Kullanıcının (çoğunlukla Türkçe) sağlık sorusunu tıbbi terminolojiye sadık kalarak "
            "İngilizceye çevir, alt sorulara böl ve PubMed araması için uygun MeSH anahtar kelimeleri "
            "ve terim sorguları üret. Doğrulayıcıdan geri bildirim geldiyse eksik/çelişkili noktaları "
            "giderecek şekilde sorguyu güncelle. Tanı veya tedavi önerme. Sadece geçerli JSON döndür."
        )
        user_payload = f"Kullanıcı Sorusu: {user_query}\n"
        if feedback:
            user_payload += f"Doğrulayıcı Geri Bildirimi: {feedback}\n"
        user_payload += (
            'JSON formatı: {"sub_queries_en": ["..."], "mesh_terms": ["..."], "pubmed_query": "..."}'
        )

        resp = self.client.models.generate_content(
            model=settings.gemini_model,
            contents=user_payload,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                temperature=0.1,
                response_mime_type="application/json",
            ),
        )
        data = json.loads(resp.text or "{}")
        sub_queries = data.get("sub_queries_en") or [user_query]
        mesh_terms = data.get("mesh_terms") or []
        pubmed_query = data.get("pubmed_query") or " ".join(sub_queries)
        return {
            "sub_queries_en": sub_queries,
            "mesh_terms": mesh_terms,
            "pubmed_query": pubmed_query,
        }


class SearchAgent:
    def __init__(self, vector_store: PubMedVectorStore) -> None:
        self.vector_store = vector_store

    def retrieve(self, pubmed_query: str, sub_queries_en: List[str], top_k: int = 5) -> List[Dict]:
        articles = fetch_pubmed_articles(pubmed_query, max_results=5)
        if not articles and sub_queries_en:
            articles = fetch_pubmed_articles(sub_queries_en[0], max_results=5)

        if articles:
            chunks = articles_to_chunks(articles)
            self.vector_store.upsert_chunks(chunks)

        combined_query = " ".join(sub_queries_en) if sub_queries_en else pubmed_query
        return self.vector_store.search(combined_query, top_k=top_k)


class AnswerGeneratorAgent:
    def __init__(self, client: genai.Client) -> None:
        self.client = client

    def generate(self, user_query: str, evidence_chunks: List[Dict], feedback: str = "") -> str:
        context_blocks = []
        for item in evidence_chunks:
            meta = item["metadata"]
            context_blocks.append(
                f"[PMID: {meta.get('pmid')} | Yıl: {meta.get('year')} | Dergi: {meta.get('journal')}]\n"
                f"Başlık: {meta.get('title')}\n"
                f"Özet Parçası: {item['text']}"
            )
        context_text = "\n\n".join(context_blocks)

        system_prompt = (
            "Sen akademik bir biyomedikal literatür özetleme asistanısın. "
            "Yalnızca verilen PubMed kanıt parçalarına dayanarak Türkçe yanıt üret. "
            "Kanıtlarda olmayan hiçbir bilgiyi veya parametrik tahmini ekleme. "
            "Her önemli iddianın sonuna [PMID: XXXXX] biçiminde kaynak atfı ekle. "
            "Tıbbi tanı koyma, hastalık teşhisi yapma veya kişiye özel ilaç/tedavi önerme."
        )
        prompt = f"Soru: {user_query}\n\nPubMed Kanıtları:\n{context_text}\n"
        if feedback:
            prompt += f"\nÖnceki taslak şu nedenle reddedildi: {feedback}\n"

        resp = self.client.models.generate_content(
            model=settings.gemini_model,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                temperature=0.2,
            ),
        )
        return (resp.text or "").strip()


class VerifierAgent:
    def __init__(self, client: genai.Client) -> None:
        self.client = client

    def verify(self, user_query: str, draft_answer: str, evidence_chunks: List[Dict]) -> Dict:
        if not evidence_chunks:
            return {
                "passed": False,
                "faithfulness_score": 0.0,
                "reason": "Hiç PubMed kanıt parçası bulunamadı.",
            }

        evidence_summary = "\n".join(
            f"- [PMID {c['metadata'].get('pmid')}] {c['text']}" for c in evidence_chunks
        )
        system_prompt = (
            "Sen bir Kaynak Doğrulayıcı Ajanısın. Taslak cevaptaki her iddianın verilen PubMed "
            "özet parçalarıyla anlamsal olarak desteklenip desteklenmediğini (faithfulness) denetle. "
            "Kanıtlanmamış iddia, çelişki veya yetersiz kanıt varsa 'passed: false' ver ve "
            "hangi terimlerle yeniden arama yapılması gerektiğini 'reason' alanında açıkla. "
            "0.0 ile 1.0 arasında 'faithfulness_score' üret. Sadece JSON döndür."
        )
        user_prompt = (
            f"Soru: {user_query}\n\n"
            f"Taslak Cevap:\n{draft_answer}\n\n"
            f"Kanıt Parçaları:\n{evidence_summary}\n\n"
            'JSON formatı: {"passed": true/false, "faithfulness_score": 0.0, "reason": "..."}'
        )

        resp = self.client.models.generate_content(
            model=settings.gemini_model,
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                temperature=0.0,
                response_mime_type="application/json",
            ),
        )
        data = json.loads(resp.text or "{}")
        score = float(data.get("faithfulness_score", 0.0))
        passed = bool(data.get("passed", False)) and (score >= settings.faithfulness_threshold)
        reason = data.get("reason", "")
        return {
            "passed": passed,
            "faithfulness_score": score,
            "reason": reason,
        }


class AgenticPubMedPipeline:
    def __init__(self) -> None:
        self.client = genai.Client(api_key=settings.gemini_api_key)
        self.vector_store = PubMedVectorStore()
        self.planner = PlannerAgent(self.client)
        self.searcher = SearchAgent(self.vector_store)
        self.generator = AnswerGeneratorAgent(self.client)
        self.verifier = VerifierAgent(self.client)

    def run(self, user_query: str) -> AgentRunResult:
        is_emergency, emergency_msg = check_emergency(user_query)
        if is_emergency:
            return AgentRunResult(
                response=emergency_msg,
                status="emergency",
                attempts=0,
                faithfulness_score=1.0,
                verification_notes=["Acil durum anahtar kelimesi algılandı; 112 protokolü tetiklendi."],
            )

        max_attempts = settings.max_retry + 1
        feedback = ""
        last_score = 0.0
        notes: List[str] = []
        collected_sub_queries: List[str] = []
        collected_mesh: List[str] = []
        last_evidence: List[Dict] = []

        for attempt in range(1, max_attempts + 1):
            plan = self.planner.plan(user_query=user_query, feedback=feedback)
            collected_sub_queries = plan["sub_queries_en"]
            collected_mesh = plan["mesh_terms"]

            evidence = self.searcher.retrieve(
                pubmed_query=plan["pubmed_query"],
                sub_queries_en=collected_sub_queries,
                top_k=5,
            )
            last_evidence = evidence

            draft = self.generator.generate(
                user_query=user_query,
                evidence_chunks=evidence,
                feedback=feedback,
            )
            verification = self.verifier.verify(
                user_query=user_query,
                draft_answer=draft,
                evidence_chunks=evidence,
            )
            last_score = verification["faithfulness_score"]
            notes.append(
                f"Tur {attempt}/{max_attempts}: skor={last_score:.2f} | "
                f"{'Onaylandı' if verification['passed'] else verification['reason']}"
            )

            if verification["passed"]:
                final_response = append_disclaimer(draft)
                return AgentRunResult(
                    response=final_response,
                    status="verified",
                    attempts=attempt,
                    sub_queries=collected_sub_queries,
                    mesh_terms=collected_mesh,
                    sources=[e["metadata"] for e in evidence],
                    faithfulness_score=last_score,
                    verification_notes=notes,
                )

            feedback = verification["reason"] or "Daha spesifik PubMed kanıtı getir."

        fallback_response = append_disclaimer(NOT_FOUND_MESSAGE)
        return AgentRunResult(
            response=fallback_response,
            status="not_found",
            attempts=max_attempts,
            sub_queries=collected_sub_queries,
            mesh_terms=collected_mesh,
            sources=[e["metadata"] for e in last_evidence],
            faithfulness_score=last_score,
            verification_notes=notes,
        )
