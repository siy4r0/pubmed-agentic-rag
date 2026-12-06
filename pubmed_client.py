import re
from typing import Dict, List
from Bio import Entrez
from config import settings

Entrez.email = settings.pubmed_email
Entrez.tool = "PubMedAgenticRAG"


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
    step = max(1, chunk_size - overlap)
    while start < len(text):
        end = start + chunk_size
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        start += step
    return chunks


def fetch_pubmed_articles(query: str, max_results: int = 5) -> List[Dict]:
    try:
        search_handle = Entrez.esearch(db="pubmed", term=query, retmax=max_results, sort="relevance")
        search_record = Entrez.read(search_handle)
        search_handle.close()

        pmids = search_record.get("IdList", [])
        if not pmids:
            return []

        fetch_handle = Entrez.efetch(db="pubmed", id=",".join(pmids), rettype="xml", retmode="xml")
        records = Entrez.read(fetch_handle)
        fetch_handle.close()
    except Exception:
        return []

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
