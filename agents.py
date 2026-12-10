import json
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple
from google import genai
from google.genai import types
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential
from config import settings
from pubmed_client import PubMedConnectionError, articles_to_chunks, fetch_pubmed_articles
from safety import NOT_FOUND_MESSAGE, append_disclaimer, check_emergency
from vector_store import PubMedVectorStore


PMID_PATTERN = re.compile(r"\bPMID\s*:?\s*(\d{4,10})\b", re.IGNORECASE)


@dataclass
class AgentRunResult:
    response: str
    status: str
    attempts: int
    sub_queries: List[str] = field(default_factory=list)
    mesh_terms: List[str] = field(default_factory=list)
    sources: List[Dict] = field(default_factory=list)
    faithfulness_score: float = 0.0
    llm_faithfulness_score: float = 0.0
    deterministic_citation_score: float = 0.0
    verification_notes: List[str] = field(default_factory=list)
    trace_log: List[Dict] = field(default_factory=list)


def extract_cited_pmids(text: str) -> List[str]:
    if not text:
        return []
    seen: Set[str] = set()
    ordered: List[str] = []
    for match in PMID_PATTERN.finditer(text):
        pmid = match.group(1).strip()
        if pmid and pmid not in seen:
            seen.add(pmid)
            ordered.append(pmid)
    return ordered


def find_uncited_paragraphs(answer_text: str) -> List[str]:
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", answer_text or "") if p.strip()]
    uncited: List[str] = []
    for para in paragraphs:
        if para.startswith("#") or para.startswith("---") or para.startswith("*Bilgilendirme") or para.startswith("*Disclaimer"):
            continue
        if len(para) < 40:
            continue
        if not PMID_PATTERN.search(para):
            uncited.append(para[:120])
    return uncited


def deterministic_citation_check(answer_text: str, evidence_chunks: List[Dict]) -> Dict:
    cited_pmids = extract_cited_pmids(answer_text)
    available_pmids: Set[str] = {
        str((c.get("metadata") or {}).get("pmid", "")).strip()
        for c in (evidence_chunks or [])
        if str((c.get("metadata") or {}).get("pmid", "")).strip()
    }
    hallucinated_pmids = [p for p in cited_pmids if p not in available_pmids]
    verified_cited_pmids = [p for p in cited_pmids if p in available_pmids]
    uncited_paragraphs = find_uncited_paragraphs(answer_text)

    if not cited_pmids:
        citation_ratio = 0.0
    else:
        citation_ratio = len(verified_cited_pmids) / len(cited_pmids)

    paragraph_penalty = min(0.25, 0.08 * len(uncited_paragraphs))
    deterministic_score = round(max(0.0, min(1.0, citation_ratio - paragraph_penalty)), 4)

    passed = bool(cited_pmids) and len(hallucinated_pmids) == 0 and len(uncited_paragraphs) == 0
    issues: List[str] = []
    if not cited_pmids:
        issues.append("Yanıtta hiç PMID kaynak atfı bulunamadı.")
    if hallucinated_pmids:
        issues.append(f"Kanıt listesinde olmayan PMID atıfları tespit edildi: {', '.join(hallucinated_pmids)}")
    if uncited_paragraphs:
        issues.append(f"{len(uncited_paragraphs)} paragrafta kaynak atfı eksik.")

    return {
        "passed": passed,
        "deterministic_score": deterministic_score,
        "cited_pmids": cited_pmids,
        "verified_cited_pmids": verified_cited_pmids,
        "hallucinated_pmids": hallucinated_pmids,
        "uncited_paragraphs": uncited_paragraphs,
        "issues": issues,
    }


class PlannerAgent:
    def __init__(self, client: genai.Client) -> None:
        self.client = client

    @retry(
        reraise=True,
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=6),
        retry=retry_if_exception_type(Exception),
    )
    def _call_model(self, system_prompt: str, user_payload: str) -> str:
        resp = self.client.models.generate_content(
            model=settings.gemini_model,
            contents=user_payload,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                temperature=0.1,
                response_mime_type="application/json",
            ),
        )
        return resp.text or "{}"

    def plan(self, user_query: str, feedback: str = "") -> Dict:
        system_prompt = (
            "Sen bir biyomedikal araştırma Planlayıcı Ajanısın. "
            "Kullanıcının (çoğunlukla Türkçe) sağlık sorusunu tıbbi terminolojiye sadık kalarak "
            "İngilizceye çevir, alt sorulara böl ve PubMed araması için uygun MeSH anahtar kelimeleri "
            "ve terim sorguları üret. Doğrulayıcıdan geri bildirim geldiyse eksik/çelişkili noktaları "
            "giderecek şekilde sorguyu güncelle. Tanı veya tedavi önerme. Sadece geçerli JSON döndür."
        )
        base_payload = f"Kullanıcı Sorusu: {user_query}\n"
        if feedback:
            base_payload += f"Doğrulayıcı Geri Bildirimi: {feedback}\n"
        base_payload += (
            'JSON formatı: {"sub_queries_en": ["..."], "mesh_terms": ["..."], "pubmed_query": "..."}'
        )

        data: Dict = {}
        for parse_try in range(2):
            payload = base_payload
            if parse_try == 1:
                payload += "\nÖnceki çıktı geçerli JSON değildi; yalnızca geçerli JSON nesnesi üret."
            raw = self._call_model(system_prompt, payload)
            try:
                parsed = json.loads(raw)
                if isinstance(parsed, dict):
                    data = parsed
                    break
            except Exception:
                data = {}

        sub_queries = data.get("sub_queries_en") or [user_query]
        if not isinstance(sub_queries, list):
            sub_queries = [str(sub_queries)]
        sub_queries = [str(q).strip() for q in sub_queries if str(q).strip()] or [user_query]

        mesh_terms = data.get("mesh_terms") or []
        if not isinstance(mesh_terms, list):
            mesh_terms = [str(mesh_terms)]
        mesh_terms = [str(m).strip() for m in mesh_terms if str(m).strip()]

        pubmed_query = str(data.get("pubmed_query") or "").strip() or " AND ".join(sub_queries[:2])
        return {
            "sub_queries_en": sub_queries,
            "mesh_terms": mesh_terms,
            "pubmed_query": pubmed_query,
        }


class SearchAgent:
    def __init__(self, vector_store: PubMedVectorStore) -> None:
        self.vector_store = vector_store

    def retrieve(
        self,
        pubmed_query: str,
        sub_queries_en: List[str],
        top_k: int = 5,
        max_articles: int = 12,
        similarity_threshold: float = 0.25,
    ) -> Tuple[List[Dict], List[str]]:
        articles = fetch_pubmed_articles(pubmed_query, max_results=max_articles)
        if not articles and sub_queries_en:
            for sub_q in sub_queries_en:
                articles = fetch_pubmed_articles(sub_q, max_results=max_articles)
                if articles:
                    break

        if not articles:
            return [], []

        chunks = articles_to_chunks(articles)
        self.vector_store.upsert_chunks(chunks)

        turn_pmids: List[str] = []
        seen_pmids: Set[str] = set()
        for art in articles:
            pmid = str(art.get("pmid", "")).strip()
            if pmid and pmid not in seen_pmids:
                seen_pmids.add(pmid)
                turn_pmids.append(pmid)

        search_queries = sub_queries_en if sub_queries_en else [pubmed_query]
        evidence = self.vector_store.search_sub_queries(
            queries=search_queries,
            top_k=top_k,
            allowed_pmids=turn_pmids,
            similarity_threshold=similarity_threshold,
        )
        return evidence, turn_pmids


class AnswerGeneratorAgent:
    def __init__(self, client: genai.Client) -> None:
        self.client = client

    @retry(
        reraise=True,
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=6),
        retry=retry_if_exception_type(Exception),
    )
    def generate(
        self,
        user_query: str,
        evidence_chunks: List[Dict],
        feedback: str = "",
        language: str = "tr",
    ) -> str:
        context_blocks = []
        for item in evidence_chunks:
            meta = item.get("metadata") or {}
            body_text = item.get("content") or item.get("text") or ""
            context_blocks.append(
                f"[PMID: {meta.get('pmid')} | Yıl: {meta.get('year')} | Dergi: {meta.get('journal')}]\n"
                f"Başlık: {meta.get('title')}\n"
                f"Özet Parçası: {body_text}"
            )
        context_text = "\n\n".join(context_blocks)

        is_en = str(language).lower().startswith("en")
        if is_en:
            system_prompt = (
                "You are an academic biomedical literature synthesis assistant. "
                "Write the response strictly in English based only on the provided PubMed evidence chunks. "
                "Do not add external assumptions or unsupported claims. "
                "Append [PMID: XXXXX] citations to every key claim. "
                "Do not provide medical diagnosis or individualized treatment advice."
            )
            prompt = f"Question: {user_query}\n\nPubMed Evidence:\n{context_text}\n"
            if feedback:
                prompt += f"\nPrevious draft was rejected because: {feedback}\n"
        else:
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

    @retry(
        reraise=True,
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=6),
        retry=retry_if_exception_type(Exception),
    )
    def _call_verifier_model(self, system_prompt: str, user_prompt: str) -> str:
        resp = self.client.models.generate_content(
            model=settings.gemini_model,
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                temperature=0.0,
                response_mime_type="application/json",
            ),
        )
        return resp.text or "{}"

    def verify(self, user_query: str, draft_answer: str, evidence_chunks: List[Dict]) -> Dict:
        det = deterministic_citation_check(draft_answer, evidence_chunks)

        if not evidence_chunks:
            return {
                "passed": False,
                "faithfulness_score": 0.0,
                "llm_score": 0.0,
                "deterministic_score": det["deterministic_score"],
                "reason": "Hiç PubMed kanıt parçası bulunamadı.",
                "deterministic": det,
            }

        evidence_summary = "\n".join(
            f"- [PMID {c.get('metadata', {}).get('pmid')}] {c.get('content') or c.get('text') or ''}"
            for c in evidence_chunks
        )
        system_prompt = (
            "Sen bir Kaynak Doğrulayıcı Ajanısın. Taslak cevaptaki her iddianın verilen PubMed "
            "özet parçalarıyla anlamsal olarak desteklenip desteklenmediğini (faithfulness) denetle. "
            "Kanıtlanmamış iddia, çelişki veya yetersiz kanıt varsa 'passed: false' ver ve "
            "hangi terimlerle yeniden arama yapılması gerektiğini 'reason' alanında açıkla. "
            "0.0 ile 1.0 arasında 'faithfulness_score' üret. Sadece JSON döndür."
        )
        base_prompt = (
            f"Soru: {user_query}\n\n"
            f"Taslak Cevap:\n{draft_answer}\n\n"
            f"Kanıt Parçaları:\n{evidence_summary}\n\n"
            'JSON formatı: {"passed": true/false, "faithfulness_score": 0.0, "reason": "..."}'
        )

        data: Dict = {}
        for parse_try in range(2):
            prompt = base_prompt
            if parse_try == 1:
                prompt += "\nÖnceki yanıt geçerli JSON değildi; yalnızca geçerli JSON döndür."
            raw = self._call_verifier_model(system_prompt, prompt)
            try:
                parsed = json.loads(raw)
                if isinstance(parsed, dict):
                    data = parsed
                    break
            except Exception:
                data = {}

        try:
            raw_score = data.get("faithfulness_score", 0.0)
            llm_score = float(0.0 if raw_score is None else raw_score)
        except (TypeError, ValueError):
            llm_score = 0.0
        llm_score = max(0.0, min(1.0, llm_score))

        combined_score = round((0.6 * llm_score) + (0.4 * det["deterministic_score"]), 4)
        llm_passed = bool(data.get("passed", False)) and (llm_score >= settings.faithfulness_threshold)
        passed = llm_passed and det["passed"] and (combined_score >= settings.faithfulness_threshold)

        reasons: List[str] = []
        llm_reason = str(data.get("reason") or "").strip()
        if llm_reason:
            reasons.append(llm_reason)
        reasons.extend(det["issues"])
        if not reasons:
            reasons.append("LLM ve deterministik PMID doğrulaması başarılı.")

        return {
            "passed": passed,
            "faithfulness_score": combined_score,
            "llm_score": llm_score,
            "deterministic_score": det["deterministic_score"],
            "reason": " | ".join(reasons),
            "deterministic": det,
        }


class AgenticPubMedPipeline:
    def __init__(self, collection_name: Optional[str] = None) -> None:
        self.client = genai.Client(api_key=settings.gemini_api_key)
        self.vector_store = PubMedVectorStore(collection_name=collection_name)
        self.planner = PlannerAgent(self.client)
        self.searcher = SearchAgent(self.vector_store)
        self.generator = AnswerGeneratorAgent(self.client)
        self.verifier = VerifierAgent(self.client)

    def _build_sources(self, evidence_chunks: List[Dict]) -> List[Dict]:
        formatted: List[Dict] = []
        for item in evidence_chunks or []:
            meta = dict(item.get("metadata") or {})
            text_val = item.get("content") or item.get("text") or ""
            entry = dict(meta)
            entry["content"] = text_val
            entry["text"] = text_val
            if "similarity" in item:
                entry["similarity"] = item["similarity"]
            formatted.append(entry)
        return formatted

    def run(
        self,
        user_query: str,
        max_attempts: Optional[int] = None,
        top_k: int = 5,
        language: str = "tr",
        max_articles: int = 12,
        similarity_threshold: float = 0.25,
    ) -> AgentRunResult:
        em_res = check_emergency(user_query); is_emergency = bool(getattr(em_res, 'is_emergency', getattr(em_res, 'triggered', False))); emergency_msg = str(getattr(em_res, 'message', getattr(em_res, 'response', 'Acil durum tespit edildi.')))
        if is_emergency:
            return AgentRunResult(
                response=emergency_msg,
                status="emergency",
                attempts=0,
                faithfulness_score=1.0,
                llm_faithfulness_score=1.0,
                deterministic_citation_score=1.0,
                verification_notes=["Acil durum protokolü tetiklendi."],
                trace_log=[
                    {
                        "attempt": 0,
                        "status": "emergency",
                        "pubmed_query": "",
                        "sub_queries_en": [],
                        "pmids": [],
                        "faithfulness_score": 1.0,
                        "reason": "Acil durum tespit edildi.",
                    }
                ],
            )

        effective_max_attempts = max(1, int(max_attempts if max_attempts is not None else settings.max_retry))
        effective_top_k = max(1, int(top_k))
        feedback = ""
        last_score = 0.0
        last_llm_score = 0.0
        last_det_score = 0.0
        notes: List[str] = []
        trace_log: List[Dict] = []
        collected_sub_queries: List[str] = []
        collected_mesh: List[str] = []
        last_evidence: List[Dict] = []

        for attempt in range(1, effective_max_attempts + 1):
            plan = self.planner.plan(user_query=user_query, feedback=feedback)
            collected_sub_queries = plan["sub_queries_en"]
            collected_mesh = plan["mesh_terms"]

            try:
                evidence, turn_pmids = self.searcher.retrieve(
                    pubmed_query=plan["pubmed_query"],
                    sub_queries_en=collected_sub_queries,
                    top_k=effective_top_k,
                    max_articles=max_articles,
                    similarity_threshold=similarity_threshold,
                )
            except PubMedConnectionError as exc:
                err_msg = (
                    "PubMed Entrez servisine şu anda ulaşılamıyor (ağ veya geçici servis hatası). "
                    "Bu durum kaynak eksikliği değildir; lütfen kısa bir süre sonra tekrar deneyin."
                )
                trace_log.append(
                    {
                        "attempt": attempt,
                        "status": "pubmed_error",
                        "pubmed_query": plan["pubmed_query"],
                        "sub_queries_en": collected_sub_queries,
                        "pmids": [],
                        "faithfulness_score": 0.0,
                        "reason": str(exc),
                    }
                )
                return AgentRunResult(
                    response=append_disclaimer(err_msg, language=language),
                    status="pubmed_error",
                    attempts=attempt,
                    sub_queries=collected_sub_queries,
                    mesh_terms=collected_mesh,
                    sources=[],
                    faithfulness_score=0.0,
                    llm_faithfulness_score=0.0,
                    deterministic_citation_score=0.0,
                    verification_notes=[f"Tur {attempt}: PubMed bağlantı hatası ({exc})"],
                    trace_log=trace_log,
                )

            last_evidence = evidence
            draft = self.generator.generate(
                user_query=user_query,
                evidence_chunks=evidence,
                feedback=feedback,
                language=language,
            )
            verification = self.verifier.verify(
                user_query=user_query,
                draft_answer=draft,
                evidence_chunks=evidence,
            )

            last_score = verification["faithfulness_score"]
            last_llm_score = verification["llm_score"]
            last_det_score = verification["deterministic_score"]

            step_note = (
                f"Tur {attempt}/{effective_max_attempts}: birleşik={last_score:.2f} "
                f"(LLM={last_llm_score:.2f}, Atıf={last_det_score:.2f}) | "
                f"{'Onaylandı' if verification['passed'] else verification['reason']}"
            )
            notes.append(step_note)

            trace_log.append(
                {
                    "attempt": attempt,
                    "status": "verified" if verification["passed"] else "retry",
                    "pubmed_query": plan["pubmed_query"],
                    "sub_queries_en": collected_sub_queries,
                    "mesh_terms": collected_mesh,
                    "pmids": turn_pmids,
                    "faithfulness_score": last_score,
                    "llm_score": last_llm_score,
                    "deterministic_score": last_det_score,
                    "reason": verification["reason"],
                }
            )

            if verification["passed"]:
                final_response = append_disclaimer(draft, language=language)
                return AgentRunResult(
                    response=final_response,
                    status="verified",
                    attempts=attempt,
                    sub_queries=collected_sub_queries,
                    mesh_terms=collected_mesh,
                    sources=self._build_sources(evidence),
                    faithfulness_score=last_score,
                    llm_faithfulness_score=last_llm_score,
                    deterministic_citation_score=last_det_score,
                    verification_notes=notes,
                    trace_log=trace_log,
                )

            feedback = verification["reason"] or "Daha spesifik PubMed kanıtı ve geçerli PMID atfı kullan."

        fallback_response = append_disclaimer(NOT_FOUND_MESSAGE, language=language)
        return AgentRunResult(
            response=fallback_response,
            status="not_found",
            attempts=effective_max_attempts,
            sub_queries=collected_sub_queries,
            mesh_terms=collected_mesh,
            sources=self._build_sources(last_evidence),
            faithfulness_score=last_score,
            llm_faithfulness_score=last_llm_score,
            deterministic_citation_score=last_det_score,
            verification_notes=notes,
            trace_log=trace_log,
        )
