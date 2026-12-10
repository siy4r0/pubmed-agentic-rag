import re
from typing import Dict, List
from Bio import Entrez
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential
from config import settings

Entrez.email = settings.pubmed_email
Entrez.tool = "PubMedAgenticRAG"


class PubMedConnectionError(RuntimeError):
    """PubMed Entrez API erişim veya ağ hatasını temsil eder."""


def clean_text(text: str) -> str:
    text = re.sub(r"\s+", " ", text or "")
    return text.strip()


def chunk_text(text: str, chunk_size: int = 700, overlap: int = 120) -> List[str]:
    text = clean_text(text)
    if not text:
        return []
    if len(text) <= chunk_size:
        return [text]

    chunks: List[str] = []
    start = 0
    n = len(text)
    min_cut_ratio = int(chunk_size * 0.55)

    while start < n:
        end = min(start + chunk_size, n)
        if end < n:
            window = text[start:end]
            sentence_breaks = [m.end() for m in re.finditer(r"[.!?](?:\s+|$)", window)]
            valid_breaks = [pos for pos in sentence_breaks if pos >= min_cut_ratio]
            if valid_breaks:
                end = start + valid_breaks[-1]
            else:
                last_space = window.rfind(" ")
                if last_space >= min_cut_ratio:
                    end = start + last_space + 1

        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)

        if end >= n:
            break

        next_start = max(start + 1, end - overlap)
        if next_start < end:
            space_after = text.find(" ", next_start, end)
            if space_after != -1:
                next_start = space_after + 1
        start = next_start

    return chunks


@retry(
    reraise=True,
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=6),
    retry=retry_if_exception_type(Exception),
)
def _esearch_with_retry(query: str, max_results: int) -> List[str]:
    search_handle = Entrez.esearch(db="pubmed", term=query, retmax=max_results, sort="relevance")
    try:
        search_record = Entrez.read(search_handle)
    finally:
        search_handle.close()
    return list(search_record.get("IdList", []))


@retry(
    reraise=True,
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=6),
    retry=retry_if_exception_type(Exception),
)
def _efetch_with_retry(pmids: List[str]) -> Dict:
    fetch_handle = Entrez.efetch(db="pubmed", id=",".join(pmids), rettype="xml", retmode="xml")
    try:
        records = Entrez.read(fetch_handle)
    finally:
        fetch_handle.close()
    return records


def fetch_pubmed_articles(query: str, max_results: int = 10) -> List[Dict]:
    try:
        pmids = _esearch_with_retry(query=query, max_results=max_results)
        if not pmids:
            return []
        records = _efetch_with_retry(pmids=pmids)
    except Exception as exc:
        raise PubMedConnectionError(f"PubMed Entrez API erişim hatası: {exc}") from exc

    articles: List[Dict] = []
    for article_wrap in records.get("PubmedArticle", []):
        medline = article_wrap.get("MedlineCitation", {})
        article = medline.get("Article", {})

        pmid = str(medline.get("PMID", ""))
        title = clean_text("".join(str(x) for x in article.get("ArticleTitle", "")))

        abstract_blocks = article.get("Abstract", {}).get("AbstractText", [])
        abstract_parts = []
        for block in abstract_blocks:
            label = block.attributes.get("Label", "") if hasattr(block, "attributes") else ""
            content = clean_text(str(block))
            if content:
                abstract_parts.append(f"{label}: {content}" if label else content)
        abstract = " ".join(abstract_parts)

        journal = clean_text(str(article.get("Journal", {}).get("Title", "Bilinmeyen Dergi")))
        pub_date = article.get("Journal", {}).get("JournalIssue", {}).get("PubDate", {})
        year = str(pub_date.get("Year") or pub_date.get("MedlineDate") or "Bilinmeyen Yıl")

        author_list = []
        for auth in article.get("AuthorList", [])[:3]:
            last = auth.get("LastName", "")
            initials = auth.get("Initials", "")
            full = f"{last} {initials}".strip()
            if full:
                author_list.append(full)
        authors = ", ".join(author_list) if author_list else "Bilinmeyen Yazar"

        if abstract:
            articles.append(
                {
                    "pmid": pmid,
                    "title": title,
                    "abstract": abstract,
                    "year": year,
                    "journal": journal,
                    "authors": authors,
                }
            )
    return articles


def articles_to_chunks(articles: List[Dict]) -> List[Dict]:
    chunk_records: List[Dict] = []
    for art in articles:
        parts = chunk_text(f"{art['title']}. {art['abstract']}")
        for idx, part in enumerate(parts):
            chunk_id = f"{art['pmid']}_chunk_{idx}"
            chunk_records.append(
                {
                    "id": chunk_id,
                    "text": part,
                    "metadata": {
                        "pmid": art["pmid"],
                        "title": art["title"],
                        "year": art["year"],
                        "journal": art["journal"],
                        "authors": art["authors"],
                    },
                }
            )
    return chunk_records
