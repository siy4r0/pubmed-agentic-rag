import json
import os
import re
from pathlib import Path
from typing import Any, Dict, List

import streamlit as st

try:
    from dotenv import load_dotenv

    load_dotenv()
except Exception:
    pass

try:
    import plotly.graph_objects as go

    HAS_PLOTLY = True
except Exception:
    HAS_PLOTLY = False


st.set_page_config(
    page_title="MedAI Agentic RAG | Biomedical & AI Evidence Studio",
    page_icon="🧬",
    layout="wide",
    initial_sidebar_state="expanded",
)


TRANSLATIONS: Dict[str, Dict[str, Any]] = {
    "tr": {
        "page_badge": "🩺 Tıbbi literatür • Yapay zeka ajanları • PMID doğrulama",
        "hero_title": "PubMed Agentic RAG Klinik & Araştırma Stüdyosu",
        "hero_sub": (
            "Biyomedikal soruları alt sorgulara ayıran, PubMed kanıtlarını getiren, yanıtı "
            "<strong>PMID</strong> kaynaklarıyla sentezleyen ve her adımı doğrulayan çoklu ajan sistemi."
        ),
        "lang_label": "🌐 Arayüz Dili / Language",
        "pipeline_heading": "🤖 Çoklu Ajan Mimarisi ve Çalışma Akışı",
        "agents": [
            ("01 • PLANNER AGENT", "Sorgu Genişletme", "Biyomedikal soruyu klinik terimler ve odaklı alt sorgulara dönüştürür."),
            ("02 • RETRIEVER AGENT", "PubMed & Vektör Arama", "İlgili bilimsel yayın özetlerini ve PMID referanslarını toplar."),
            ("03 • GENERATOR AGENT", "Kanıt Sentezi", "Elde edilen kaynaklara bağlı kalarak net ve düzenli yanıt üretir."),
            ("04 • VERIFIER AGENT", "Doğrulama & Tekrar", "Sadakat skorunu ölçer; yetersizse pipeline'ı yeniden çalıştırır."),
        ],
        "sidebar_sub": "Biyomedikal Literatür & Yapay Zeka Asistanı",
        "params_title": "⚙️ Çalışma Parametreleri",
        "max_attempts": "Maksimum Ajan Denemesi",
        "max_attempts_help": "Doğrulama eşiği sağlanmazsa sorgu genişletilerek yeniden çalıştırılır.",
        "top_k": "Kanıt / Kaynak Sayısı (Top-K)",
        "top_k_help": "İncelenecek maksimum literatür parçası sayısı.",
        "samples_title": "🧪 Örnek Tıbbi Sorular",
        "samples": [
            "Tip 2 diyabette GLP-1 reseptör agonistlerinin kardiyovasküler etkileri nelerdir?",
            "Alzheimer hastalığında nöroinflamasyon ve mikroglia aktivasyonunun mekanizması nedir?",
            "mRNA aşılarında lipid nanoparçacıkların (LNP) immün yanıttaki rolü nedir?",
            "Antibiyotik direncinde yatay gen transferi ve klinik etkileri nasıl gerçekleşir?",
        ],
        "diag_title": "🖥️ Sistem Durumu",
        "api_label": "Gemini API",
        "api_ok": "✅ Hazır",
        "api_missing": "⚠️ Eksik (.env)",
        "db_label": "Chroma PubMed DB",
        "db_ok": "✅ Mevcut",
        "db_missing": "ℹ️ Canlı / Boş",
        "model_label": "Model",
        "history_title": "🕒 Geçmiş Sorgular",
        "query_label": "Biyomedikal Araştırma Sorusu",
        "query_placeholder": "Örn: Tip 2 diyabette SGLT2 inhibitörlerinin böbrek koruyucu etkileri nelerdir?",
        "run_btn": "🚀 Ajan Pipeline'ını Çalıştır",
        "clear_btn": "🧹 Temizle",
        "empty_warning": "Lütfen önce bir biyomedikal soru girin.",
        "spinner_text": "Ajanlar çalışıyor: sorgular genişletiliyor, PubMed kanıtları taranıyor ve doğrulanıyor...",
        "init_spinner": "Ajan motoru hazırlanıyor...",
        "run_error": "Pipeline çalıştırılırken hata oluştu",
        "m_score": "Sadakat Skoru",
        "m_score_sub": "Kanıt tutarlılık puanı",
        "m_attempts": "Ajan Denemesi",
        "m_attempts_sub": "Üst sınır",
        "m_evidence": "İncelenen Kanıt",
        "m_evidence_sub": "Top-K hedefi",
        "m_pmids": "Atıf PMID",
        "m_pmids_sub": "PubMed referansı",
        "verified_pmids": "Doğrulanan PubMed Kayıtları:",
        "tabs": ["📋 Sentezlenen Yanıt", "🧭 Ajan İzleme (Trace)", "📚 PubMed Kanıtları", "📊 Grafik & Rapor"],
        "question_prefix": "**Soru:**",
        "no_answer": "_Yanıt üretilemedi._",
        "safety_prefix": "🩺 <strong>Bilgilendirme:</strong>",
        "safety_default": "Bu sistem akademik literatür analizi amaçlıdır; profesyonel tıbbi tanı veya tedavi yerine geçmez.",
        "verifier_notes": "**Doğrulayıcı Notları**",
        "chart_title": "Sadakat / Doğrulama Skoru Grafiği",
        "chart_y": "Skor",
        "chart_x": "Ajan Adımı",
        "attempt_prefix": "Deneme",
        "final_label": "Final Yanıt",
        "passed_ok": "✅ Onaylandı",
        "passed_retry": "🔄 Tekrar Denendi",
        "pubmed_q": "**PubMed Sorgusu:**",
        "exp_q": "**Genişletilmiş Sorgular:**",
        "found_pmids": "**Bulunan PMID'ler:**",
        "ver_reason": "**Doğrulayıcı Gerekçesi:**",
        "no_trace": "Bu çalıştırma için ayrıntılı trace_log kaydı bulunamadı.",
        "no_abstract": "_Özet metni bulunamadı._",
        "no_pmid_badge": "PMID Yok",
        "pubmed_record": "PubMed Kaydı",
        "no_evidence": "Gösterilecek kanıt kaydı bulunamadı.",
        "download_btn": "📥 Raporu JSON Olarak İndir",
        "json_expander": "JSON Çıktısı",
    },
    "en": {
        "page_badge": "🩺 Biomedical literature • AI agents • PMID verification",
        "hero_title": "PubMed Agentic RAG Clinical & Research Studio",
        "hero_sub": (
            "A multi-agent research platform that decomposes biomedical queries, retrieves PubMed evidence, "
            "synthesizes answers grounded in <strong>PMID</strong> citations, and verifies every step."
        ),
        "lang_label": "🌐 Arayüz Dili / Language",
        "pipeline_heading": "🤖 Multi-Agent Architecture & Execution Flow",
        "agents": [
            ("01 • PLANNER AGENT", "Query Expansion", "Breaks biomedical questions into clinical terms and focused sub-queries."),
            ("02 • RETRIEVER AGENT", "PubMed & Vector Search", "Collects relevant scientific abstracts and PMID references."),
            ("03 • GENERATOR AGENT", "Evidence Synthesis", "Generates structured, source-grounded responses with citations."),
            ("04 • VERIFIER AGENT", "Verification & Retry", "Scores faithfulness and triggers retries when evidence is insufficient."),
        ],
        "sidebar_sub": "Biomedical Literature & AI Research Assistant",
        "params_title": "⚙️ Pipeline Parameters",
        "max_attempts": "Max Agent Attempts",
        "max_attempts_help": "Re-runs with expanded queries if the verification threshold is not met.",
        "top_k": "Evidence / Source Limit (Top-K)",
        "top_k_help": "Maximum number of literature chunks evaluated per step.",
        "samples_title": "🧪 Sample Biomedical Queries",
        "samples": [
            "What are the cardiovascular effects of GLP-1 receptor agonists in type 2 diabetes?",
            "What is the mechanism of neuroinflammation and microglial activation in Alzheimer's disease?",
            "What is the role of lipid nanoparticles (LNPs) in the immune response to mRNA vaccines?",
            "How does horizontal gene transfer occur in antibiotic resistance and what are its clinical impacts?",
        ],
        "diag_title": "🖥️ System Diagnostics",
        "api_label": "Gemini API",
        "api_ok": "✅ Ready",
        "api_missing": "⚠️ Missing (.env)",
        "db_label": "Chroma PubMed DB",
        "db_ok": "✅ Available",
        "db_missing": "ℹ️ Live / Empty",
        "model_label": "Model",
        "history_title": "🕒 Query History",
        "query_label": "Biomedical Research Question",
        "query_placeholder": "e.g., What are the renoprotective mechanisms of SGLT2 inhibitors in type 2 diabetes?",
        "run_btn": "🚀 Run Agent Pipeline",
        "clear_btn": "🧹 Clear",
        "empty_warning": "Please enter a biomedical research question first.",
        "spinner_text": "Agents working: expanding queries, searching PubMed evidence, and verifying claims...",
        "init_spinner": "Initializing agent engine...",
        "run_error": "Error while running the pipeline",
        "m_score": "Faithfulness Score",
        "m_score_sub": "Evidence grounding score",
        "m_attempts": "Agent Attempts",
        "m_attempts_sub": "Max limit",
        "m_evidence": "Evidence Chunks",
        "m_evidence_sub": "Top-K target",
        "m_pmids": "Cited PMIDs",
        "m_pmids_sub": "PubMed references",
        "verified_pmids": "Verified PubMed Records:",
        "tabs": ["📋 Synthesized Answer", "🧭 Agent Trace", "📚 PubMed Evidence", "📊 Chart & Report"],
        "question_prefix": "**Question:**",
        "no_answer": "_No answer generated._",
        "safety_prefix": "🩺 <strong>Disclaimer:</strong>",
        "safety_default": "This system is intended for academic literature synthesis only and does not replace professional medical diagnosis or treatment.",
        "verifier_notes": "**Verifier Notes**",
        "chart_title": "Faithfulness / Verification Score Chart",
        "chart_y": "Score",
        "chart_x": "Agent Step",
        "attempt_prefix": "Attempt",
        "final_label": "Final Answer",
        "passed_ok": "✅ Passed",
        "passed_retry": "🔄 Retried",
        "pubmed_q": "**PubMed Query:**",
        "exp_q": "**Expanded Queries:**",
        "found_pmids": "**Retrieved PMIDs:**",
        "ver_reason": "**Verifier Rationale:**",
        "no_trace": "No detailed trace_log entries available for this run.",
        "no_abstract": "_No abstract content available._",
        "no_pmid_badge": "No PMID",
        "pubmed_record": "PubMed Record",
        "no_evidence": "No evidence items to display.",
        "download_btn": "📥 Download Report as JSON",
        "json_expander": "JSON Output",
    },
}


CUSTOM_CSS = """
<style>
    html, body, [class*="css"] {
        font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, Roboto, sans-serif;
    }

    .block-container {
        padding-top: 1.25rem;
        padding-bottom: 2.8rem;
        max-width: 1280px;
    }

    .med-hero {
        background: linear-gradient(125deg, #041e2e 0%, #093c56 52%, #0c6b86 100%);
        border: 1px solid rgba(125, 211, 252, 0.30);
        border-radius: 22px;
        padding: 1.55rem 1.8rem;
        color: #f8fafc;
        box-shadow: 0 16px 38px rgba(8, 47, 73, 0.20);
        margin-bottom: 1.15rem;
    }

    .med-hero-flex {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 1.25rem;
        flex-wrap: wrap;
    }

    .med-badge-top {
        display: inline-flex;
        align-items: center;
        gap: 0.4rem;
        padding: 0.3rem 0.78rem;
        border-radius: 999px;
        font-size: 0.75rem;
        font-weight: 700;
        letter-spacing: 0.04em;
        text-transform: uppercase;
        background: rgba(56, 189, 248, 0.16);
        border: 1px solid rgba(125, 211, 252, 0.34);
        color: #e0f2fe;
        margin-bottom: 0.55rem;
    }

    .med-title {
        font-size: 1.82rem;
        font-weight: 800;
        line-height: 1.18;
        letter-spacing: -0.025em;
        color: #ffffff;
        margin: 0 0 0.42rem 0;
    }

    .med-subtitle {
        font-size: 0.96rem;
        line-height: 1.55;
        color: #e2e8f0;
        margin: 0;
        max-width: 820px;
    }

    .pipeline-box {
        border: 1px solid rgba(14, 116, 144, 0.22);
        background: linear-gradient(180deg, rgba(14, 116, 144, 0.05), rgba(2, 132, 199, 0.02));
        border-radius: 18px;
        padding: 1.05rem 1.2rem;
        margin-bottom: 1.15rem;
    }

    .pipeline-heading {
        font-size: 0.82rem;
        font-weight: 800;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        color: #0284c7;
        margin-bottom: 0.7rem;
    }

    .agent-grid {
        display: grid;
        grid-template-columns: repeat(4, minmax(0, 1fr));
        gap: 0.75rem;
    }

    @media (max-width: 920px) {
        .agent-grid {
            grid-template-columns: repeat(2, minmax(0, 1fr));
        }
    }

    .agent-card {
        border: 1px solid rgba(148, 163, 184, 0.28);
        border-top: 4px solid #0284c7;
        border-radius: 14px;
        padding: 0.82rem 0.92rem;
        background: #f8fafc;
    }

    .agent-card.c-plan { border-top-color: #0284c7; }
    .agent-card.c-search { border-top-color: #0d9488; }
    .agent-card.c-gen { border-top-color: #4f46e5; }
    .agent-card.c-ver { border-top-color: #059669; }

    .agent-tag {
        font-size: 0.7rem;
        font-weight: 800;
        letter-spacing: 0.04em;
        color: #475569;
        margin-bottom: 0.18rem;
    }

    .agent-title {
        font-size: 0.95rem;
        font-weight: 700;
        color: #0f172a;
        margin-bottom: 0.22rem;
    }

    .agent-text {
        font-size: 0.8rem;
        line-height: 1.42;
        color: #334155;
    }

    .metric-box {
        border: 1px solid rgba(148, 163, 184, 0.25);
        border-radius: 16px;
        padding: 0.95rem 1.05rem;
        background: rgba(2, 132, 199, 0.03);
    }

    .metric-title {
        font-size: 0.75rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.03em;
        opacity: 0.72;
        margin-bottom: 0.25rem;
    }

    .metric-num {
        font-size: 1.6rem;
        font-weight: 800;
        line-height: 1.15;
    }

    .metric-sub {
        font-size: 0.76rem;
        opacity: 0.72;
        margin-top: 0.22rem;
    }

    .synthesis-card {
        border: 1px solid rgba(2, 132, 199, 0.26);
        border-left: 5px solid #0284c7;
        border-radius: 16px;
        padding: 1.25rem 1.45rem;
        background: rgba(2, 132, 199, 0.03);
        line-height: 1.68;
        font-size: 0.98rem;
    }

    .clinical-note {
        border: 1px solid rgba(217, 119, 6, 0.36);
        background: rgba(245, 158, 11, 0.09);
        border-radius: 12px;
        padding: 0.9rem 1.1rem;
        font-size: 0.9rem;
        margin-top: 0.9rem;
    }

    .evidence-box {
        border: 1px solid rgba(148, 163, 184, 0.26);
        border-radius: 15px;
        padding: 1rem 1.15rem;
        background: rgba(128, 128, 128, 0.03);
        margin-bottom: 0.9rem;
    }

    .pmid-tag {
        display: inline-block;
        padding: 0.22rem 0.68rem;
        border-radius: 999px;
        font-size: 0.78rem;
        font-weight: 700;
        background: rgba(2, 132, 199, 0.14);
        border: 1px solid rgba(2, 132, 199, 0.36);
        color: #0369a1;
        margin-right: 0.38rem;
        margin-bottom: 0.35rem;
    }

    .ver-ok {
        display: inline-block;
        padding: 0.2rem 0.62rem;
        border-radius: 999px;
        font-size: 0.76rem;
        font-weight: 700;
        background: rgba(16, 185, 129, 0.15);
        border: 1px solid rgba(16, 185, 129, 0.38);
        color: #047857;
    }

    .ver-retry {
        display: inline-block;
        padding: 0.2rem 0.62rem;
        border-radius: 999px;
        font-size: 0.76rem;
        font-weight: 700;
        background: rgba(245, 158, 11, 0.16);
        border: 1px solid rgba(245, 158, 11, 0.40);
        color: #b45309;
    }
</style>
"""
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)


@st.cache_resource(show_spinner=False)
def _get_cached_pipeline() -> Any:
    from agents import AgenticPubMedPipeline

    return AgenticPubMedPipeline()


def _extract_pmids(text: str) -> List[str]:
    if not text:
        return []
    matches = re.findall(r"\bPMID[:\s#-]*(\d{6,9})\b", text, flags=re.IGNORECASE)
    unique_ids: List[str] = []
    for item in matches:
        if item not in unique_ids:
            unique_ids.append(item)
    return unique_ids


def _normalize_output(raw_res: Any, query_text: str) -> Dict[str, Any]:
    if isinstance(raw_res, dict):
        getter = raw_res.get
    else:
        getter = lambda key, default=None: getattr(raw_res, key, default)

    answer = (
        getter("answer")
        or getter("final_answer")
        or getter("response")
        or getter("output")
        or ""
    )
    if not isinstance(answer, str):
        answer = str(answer)

    raw_score = getter("faithfulness_score")
    if raw_score is None:
        raw_score = getter("score", 0.0)
    try:
        score = float(raw_score)
    except Exception:
        score = 0.0

    trace_log = getter("trace_log")
    if not isinstance(trace_log, list):
        trace_log = []

    raw_attempts = getter("attempts")
    if raw_attempts is None:
        raw_attempts = getter("num_attempts")
    if raw_attempts is None:
        raw_attempts = len(trace_log) if trace_log else 1
    try:
        attempts = int(raw_attempts)
    except Exception:
        attempts = 1

    notes = getter("verification_notes")
    if not isinstance(notes, list):
        notes = []

    raw_docs = (
        getter("evidence")
        or getter("retrieved_docs")
        or getter("contexts")
        or getter("sources")
        or []
    )
    if not isinstance(raw_docs, list):
        raw_docs = []

    evidence_list: List[Dict[str, Any]] = []
    for idx, doc in enumerate(raw_docs, start=1):
        if isinstance(doc, dict):
            meta = doc.get("metadata") if isinstance(doc.get("metadata"), dict) else {}
            pmid = str(
                doc.get("pmid")
                or doc.get("PMID")
                or meta.get("pmid")
                or meta.get("PMID")
                or ""
            ).strip()
            title = str(
                doc.get("title")
                or meta.get("title")
                or meta.get("article_title")
                or f"PubMed #{idx}"
            ).strip()
            content = str(
                doc.get("text")
                or doc.get("content")
                or doc.get("abstract")
                or doc.get("page_content")
                or ""
            ).strip()
            year = str(meta.get("year") or meta.get("pub_year") or doc.get("year") or "").strip()
            journal = str(meta.get("journal") or doc.get("journal") or "").strip()
            evidence_list.append(
                {
                    "index": idx,
                    "pmid": pmid,
                    "title": title,
                    "content": content,
                    "year": year,
                    "journal": journal,
                }
            )
        else:
            txt = str(doc).strip()
            found_ids = _extract_pmids(txt)
            evidence_list.append(
                {
                    "index": idx,
                    "pmid": found_ids[0] if found_ids else "",
                    "title": f"Evidence #{idx}",
                    "content": txt,
                    "year": "",
                    "journal": "",
                }
            )

    cited_pmids = getter("cited_pmids")
    if not isinstance(cited_pmids, list):
        cited_pmids = []

    merged_pmids: List[str] = []
    for p in cited_pmids:
        ps = str(p).strip()
        if ps and ps not in merged_pmids:
            merged_pmids.append(ps)

    for ev in evidence_list:
        if ev["pmid"] and ev["pmid"] not in merged_pmids:
            merged_pmids.append(ev["pmid"])

    for step in trace_log:
        if isinstance(step, dict) and isinstance(step.get("pmids"), list):
            for p in step["pmids"]:
                ps = str(p).strip()
                if ps and ps not in merged_pmids:
                    merged_pmids.append(ps)

    for p in _extract_pmids(answer):
        if p not in merged_pmids:
            merged_pmids.append(p)

    safety_note = getter("safety_warning") or getter("disclaimer") or ""

    return {
        "query": query_text,
        "answer": answer,
        "faithfulness_score": score,
        "attempts": attempts,
        "notes": notes,
        "trace_log": trace_log,
        "evidence": evidence_list,
        "cited_pmids": merged_pmids,
        "safety_note": str(safety_note).strip(),
    }


def _invoke_pipeline(query_text: str, max_attempts: int, top_k: int, lang: str, init_msg: str) -> Any:
    with st.spinner(init_msg):
        pipeline = _get_cached_pipeline()

    run_method = getattr(pipeline, "run", None)
    if not callable(run_method):
        raise AttributeError("AgenticPubMedPipeline içinde 'run' metodu bulunamadı.")

    attempts_kwargs = [
        {"user_query": query_text, "max_attempts": max_attempts, "top_k": top_k, "language": lang},
        {"query_text": query_text, "max_attempts": max_attempts, "top_k": top_k, "language": lang},
        {"query": query_text, "max_attempts": max_attempts, "top_k": top_k, "language": lang},
        {"user_query": query_text, "max_attempts": max_attempts, "top_k": top_k},
        {"query_text": query_text, "max_attempts": max_attempts, "top_k": top_k},
        {"user_query": query_text, "max_attempts": max_attempts},
        {"query_text": query_text, "max_attempts": max_attempts},
        {"user_query": query_text},
        {"query_text": query_text},
    ]
    last_err = None
    for kw in attempts_kwargs:
        try:
            return run_method(**kw)
        except TypeError as err:
            last_err = err
            continue
    try:
        return run_method(query_text)
    except Exception:
        if last_err:
            raise last_err
        raise


def _env_summary() -> Dict[str, Any]:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    key_ok = bool(api_key) and "buraya_kendi_api_anahtarinizi_yazin" not in api_key
    db_dir = Path("chroma_pubmed_db")
    db_ok = db_dir.exists() and any(db_dir.iterdir()) if db_dir.exists() else False
    return {
        "key_ok": key_ok,
        "db_ok": db_ok,
        "model": os.getenv("GEMINI_MODEL", "config.py"),
    }


def _render_score_chart(res: Dict[str, Any], t: Dict[str, Any]) -> None:
    steps = res.get("trace_log") or []
    labels: List[str] = []
    scores: List[float] = []

    for idx, step in enumerate(steps, start=1):
        if isinstance(step, dict):
            labels.append(f"{t['attempt_prefix']} #{step.get('attempt', idx)}")
            raw_s = step.get("faithfulness_score", res["faithfulness_score"])
            try:
                scores.append(float(raw_s))
            except Exception:
                scores.append(res["faithfulness_score"])

    if not labels:
        labels = [t["final_label"]]
        scores = [res["faithfulness_score"]]

    if HAS_PLOTLY:
        fig = go.Figure(
            data=[
                go.Bar(
                    x=labels,
                    y=scores,
                    marker_color="#0284c7",
                    text=[f"{s:.2f}" for s in scores],
                    textposition="outside",
                )
            ]
        )
        fig.update_layout(
            title=t["chart_title"],
            yaxis=dict(range=[0, 1.15], title=t["chart_y"]),
            xaxis=dict(title=t["chart_x"]),
            height=265,
            margin=dict(l=18, r=18, t=44, b=18),
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(128,128,128,0.04)",
        )
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.bar_chart({t["chart_x"]: labels, t["chart_y"]: scores}, x=t["chart_x"], y=t["chart_y"], height=240)


def _on_lang_change() -> None:
    new_lang = st.session_state.get("lang_radio", "tr")
    old_lang = st.session_state.get("lang", "tr")
    if new_lang != old_lang:
        old_samples = TRANSLATIONS[old_lang]["samples"]
        new_samples = TRANSLATIONS[new_lang]["samples"]
        current_q = st.session_state.get("query_box", "")
        if current_q in old_samples:
            st.session_state.query_box = new_samples[old_samples.index(current_q)]
        st.session_state.lang = new_lang


if "lang" not in st.session_state:
    st.session_state.lang = "tr"
if "history" not in st.session_state:
    st.session_state.history = []
if "active_result" not in st.session_state:
    st.session_state.active_result = None
if "query_box" not in st.session_state:
    st.session_state.query_box = TRANSLATIONS["tr"]["samples"][0]


env_info = _env_summary()

with st.sidebar:
    st.radio(
        TRANSLATIONS[st.session_state.lang]["lang_label"],
        options=["tr", "en"],
        key="lang_radio",
        index=0 if st.session_state.lang == "tr" else 1,
        format_func=lambda code: "🇹🇷 Türkçe" if code == "tr" else "🇬🇧 English",
        on_change=_on_lang_change,
        horizontal=True,
    )

    t = TRANSLATIONS[st.session_state.lang]

    st.markdown("### 🧬 MedAI Agentic RAG")
    st.caption(t["sidebar_sub"])

    st.divider()
    st.markdown(f"### {t['params_title']}")
    max_attempts = st.slider(
        t["max_attempts"],
        min_value=1,
        max_value=5,
        value=2,
        help=t["max_attempts_help"],
    )
    top_k = st.slider(
        t["top_k"],
        min_value=2,
        max_value=12,
        value=5,
        help=t["top_k_help"],
    )

    st.divider()
    st.markdown(f"### {t['samples_title']}")
    for idx, q in enumerate(t["samples"]):
        short_q = q[:44] + ("..." if len(q) > 44 else "")
        if st.button(f"🔹 {short_q}", key=f"q_sample_{st.session_state.lang}_{idx}", use_container_width=True):
            st.session_state.query_box = q

    st.divider()
    st.markdown(f"### {t['diag_title']}")
    st.write(f"**{t['api_label']}:** {t['api_ok'] if env_info['key_ok'] else t['api_missing']}")
    st.write(f"**{t['db_label']}:** {t['db_ok'] if env_info['db_ok'] else t['db_missing']}")
    st.caption(f"{t['model_label']}: {env_info['model']}")

    if st.session_state.history:
        st.divider()
        st.markdown(f"### {t['history_title']}")
        for idx, past in enumerate(reversed(st.session_state.history[-6:])):
            lbl = f"{past['query'][:32]}... ({past['faithfulness_score']:.2f})"
            if st.button(lbl, key=f"past_item_{idx}", use_container_width=True):
                st.session_state.active_result = past


t = TRANSLATIONS[st.session_state.lang]

st.markdown(
    f"""
    <div class="med-hero">
        <div class="med-hero-flex">
            <div style="flex: 1; min-width: 280px;">
                <div class="med-badge-top">{t["page_badge"]}</div>
                <div class="med-title">{t["hero_title"]}</div>
                <div class="med-subtitle">{t["hero_sub"]}</div>
            </div>
            <div style="flex-shrink: 0;">
                <svg width="144" height="98" viewBox="0 0 144 98" fill="none" xmlns="http://www.w3.org/2000/svg">
                    <rect x="4" y="4" width="136" height="90" rx="18" fill="rgba(255,255,255,0.08)" stroke="rgba(186,230,253,0.38)" stroke-width="1.5"/>
                    <path d="M30 20C46 33 46 65 30 78" stroke="#7dd3fc" stroke-width="2.8" stroke-linecap="round"/>
                    <path d="M56 20C40 33 40 65 56 78" stroke="#34d399" stroke-width="2.8" stroke-linecap="round"/>
                    <line x1="35" y1="31" x2="51" y2="31" stroke="#e0f2fe" stroke-width="1.8" stroke-linecap="round"/>
                    <line x1="39" y1="49" x2="47" y2="49" stroke="#e0f2fe" stroke-width="1.8" stroke-linecap="round"/>
                    <line x1="35" y1="67" x2="51" y2="67" stroke="#e0f2fe" stroke-width="1.8" stroke-linecap="round"/>
                    <circle cx="96" cy="31" r="7.5" fill="#38bdf8"/>
                    <circle cx="96" cy="67" r="7.5" fill="#34d399"/>
                    <circle cx="118" cy="49" r="6.5" fill="#fbbf24"/>
                    <line x1="72" y1="49" x2="96" y2="31" stroke="#bae6fd" stroke-width="1.7"/>
                    <line x1="72" y1="49" x2="96" y2="67" stroke="#bae6fd" stroke-width="1.7"/>
                    <line x1="96" y1="31" x2="118" y2="49" stroke="#bae6fd" stroke-width="1.7"/>
                    <line x1="96" y1="67" x2="118" y2="49" stroke="#bae6fd" stroke-width="1.7"/>
                </svg>
            </div>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)


ag = t["agents"]
st.markdown(
    f"""
    <div class="pipeline-box">
        <div class="pipeline-heading">{t["pipeline_heading"]}</div>
        <div class="agent-grid">
            <div class="agent-card c-plan">
                <div class="agent-tag">{ag[0][0]}</div>
                <div class="agent-title">{ag[0][1]}</div>
                <div class="agent-text">{ag[0][2]}</div>
            </div>
            <div class="agent-card c-search">
                <div class="agent-tag">{ag[1][0]}</div>
                <div class="agent-title">{ag[1][1]}</div>
                <div class="agent-text">{ag[1][2]}</div>
            </div>
            <div class="agent-card c-gen">
                <div class="agent-tag">{ag[2][0]}</div>
                <div class="agent-title">{ag[2][1]}</div>
                <div class="agent-text">{ag[2][2]}</div>
            </div>
            <div class="agent-card c-ver">
                <div class="agent-tag">{ag[3][0]}</div>
                <div class="agent-title">{ag[3][1]}</div>
                <div class="agent-text">{ag[3][2]}</div>
            </div>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)


with st.form("med_rag_form", clear_on_submit=False):
    user_query = st.text_area(
        t["query_label"],
        key="query_box",
        height=92,
        placeholder=t["query_placeholder"],
    )
    b1, b2 = st.columns([3, 1])
    with b1:
        submitted = st.form_submit_button(t["run_btn"], type="primary", use_container_width=True)
    with b2:
        cleared = st.form_submit_button(t["clear_btn"], use_container_width=True)

if cleared:
    st.session_state.query_box = ""
    st.session_state.active_result = None
    st.rerun()

if submitted:
    clean_q = (user_query or "").strip()
    if not clean_q:
        st.warning(t["empty_warning"])
    else:
        with st.spinner(t["spinner_text"]):
            try:
                raw_out = _invoke_pipeline(
                    clean_q,
                    max_attempts=max_attempts,
                    top_k=top_k,
                    lang=st.session_state.lang,
                    init_msg=t["init_spinner"],
                )
                normalized = _normalize_output(raw_out, clean_q)
                st.session_state.active_result = normalized
                st.session_state.history.append(normalized)
            except Exception as err:
                st.error(f"{t['run_error']}: {err}")


res = st.session_state.active_result
if res:
    st.divider()

    m1, m2, m3, m4 = st.columns(4)
    with m1:
        st.markdown(
            f"""
            <div class="metric-box">
                <div class="metric-title">{t["m_score"]}</div>
                <div class="metric-num">{res['faithfulness_score']:.2f}</div>
                <div class="metric-sub">{t["m_score_sub"]}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with m2:
        st.markdown(
            f"""
            <div class="metric-box">
                <div class="metric-title">{t["m_attempts"]}</div>
                <div class="metric-num">{res['attempts']}</div>
                <div class="metric-sub">{t["m_attempts_sub"]}: {max_attempts}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with m3:
        st.markdown(
            f"""
            <div class="metric-box">
                <div class="metric-title">{t["m_evidence"]}</div>
                <div class="metric-num">{len(res['evidence'])}</div>
                <div class="metric-sub">{t["m_evidence_sub"]}: {top_k}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with m4:
        st.markdown(
            f"""
            <div class="metric-box">
                <div class="metric-title">{t["m_pmids"]}</div>
                <div class="metric-num">{len(res['cited_pmids'])}</div>
                <div class="metric-sub">{t["m_pmids_sub"]}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    if res["cited_pmids"]:
        st.write("")
        pmid_html = "".join(
            f'<a href="https://pubmed.ncbi.nlm.nih.gov/{p}/" target="_blank" style="text-decoration:none;">'
            f'<span class="pmid-tag">📄 PMID {p} ↗</span></a>'
            for p in res["cited_pmids"]
        )
        st.markdown(f"**{t['verified_pmids']}** {pmid_html}", unsafe_allow_html=True)

    st.write("")

    t1, t2, t3, t4 = st.tabs(t["tabs"])

    with t1:
        left_col, right_col = st.columns([2.2, 1])
        with left_col:
            st.markdown(f"{t['question_prefix']} {res['query']}")
            st.markdown(
                f'<div class="synthesis-card">{res["answer"] or t["no_answer"]}</div>',
                unsafe_allow_html=True,
            )
            safety_msg = res["safety_note"] or t["safety_default"]
            st.markdown(
                f'<div class="clinical-note">{t["safety_prefix"]} {safety_msg}</div>',
                unsafe_allow_html=True,
            )
        with right_col:
            _render_score_chart(res, t)
            if res["notes"]:
                st.markdown(t["verifier_notes"])
                for note in res["notes"]:
                    st.markdown(f"- {note}")

    with t2:
        trace_items = res["trace_log"]
        if trace_items:
            for idx, item in enumerate(trace_items, start=1):
                if isinstance(item, dict):
                    att = item.get("attempt", idx)
                    passed = item.get("passed", True)
                    sc = item.get("faithfulness_score", res["faithfulness_score"])
                    pill = (
                        f'<span class="ver-ok">{t["passed_ok"]}</span>'
                        if passed
                        else f'<span class="ver-retry">{t["passed_retry"]}</span>'
                    )
                    with st.expander(f"{t['attempt_prefix']} #{att} — {t['m_score']}: {sc}", expanded=(idx == len(trace_items))):
                        st.markdown(pill, unsafe_allow_html=True)
                        if item.get("pubmed_query"):
                            st.markdown(f"{t['pubmed_q']} `{item['pubmed_query']}`")
                        exp_list = item.get("expanded_queries") or []
                        if exp_list:
                            st.markdown(t["exp_q"])
                            for eq in exp_list:
                                st.markdown(f"- {eq}")
                        step_pmids = item.get("pmids") or []
                        if step_pmids:
                            st.markdown(f"{t['found_pmids']} " + ", ".join(str(x) for x in step_pmids))
                        if item.get("reason"):
                            st.markdown(f"{t['ver_reason']} {item['reason']}")
                else:
                    st.write(item)
        else:
            st.info(t["no_trace"])

    with t3:
        ev_rows = res["evidence"]
        if ev_rows:
            for ev in ev_rows:
                p_id = ev.get("pmid") or ""
                p_badge = (
                    f'<a href="https://pubmed.ncbi.nlm.nih.gov/{p_id}/" target="_blank" style="text-decoration:none;">'
                    f'<span class="pmid-tag">PMID {p_id} ↗</span></a>'
                    if p_id
                    else f'<span class="pmid-tag">{t["no_pmid_badge"]}</span>'
                )
                meta_info = [x for x in [ev.get("journal"), ev.get("year")] if x]
                meta_txt = f" · *{' • '.join(meta_info)}*" if meta_info else ""
                st.markdown(
                    f"""
                    <div class="evidence-box">
                        <div>{p_badge} <strong>{ev.get("title")}</strong>{meta_txt}</div>
                        <div style="margin-top:0.55rem; font-size:0.92rem; line-height:1.58;">
                            {ev.get("content") or t["no_abstract"]}
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
        elif res["cited_pmids"]:
            for p_id in res["cited_pmids"]:
                st.markdown(f"- [{t['pubmed_record']} — PMID {p_id}](https://pubmed.ncbi.nlm.nih.gov/{p_id}/)")
        else:
            st.info(t["no_evidence"])

    with t4:
        _render_score_chart(res, t)
        report_data = {
            "language": st.session_state.lang,
            "query": res["query"],
            "faithfulness_score": res["faithfulness_score"],
            "attempts": res["attempts"],
            "cited_pmids": res["cited_pmids"],
            "trace_log": res["trace_log"],
            "answer": res["answer"],
        }
        st.download_button(
            label=t["download_btn"],
            data=json.dumps(report_data, ensure_ascii=False, indent=2),
            file_name="pubmed_agentic_rag_raporu.json",
            mime="application/json",
            use_container_width=True,
        )
        with st.expander(t["json_expander"]):
            st.json(report_data)