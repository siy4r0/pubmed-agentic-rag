import json
from pathlib import Path

eval_data = json.loads(Path("evaluation_results.json").read_text(encoding="utf-8"))
q04 = eval_data[0]

q04_section = f"""
---

## 6. Mevcut Değerlendirme Kaydı (`{q04["ID"]}`)
- **Kategori / Dil:** `{q04["Kategori"]}` / `{q04["Dil"]}`
- **Soru:** {q04["Soru"]}
- **Çalışma Süreleri:** No-RAG = `{q04["No-RAG Süre (sn)"]} sn`, Klasik RAG = `{q04["Klasik RAG Süre (sn)"]} sn`, Agentic RAG = `{q04["Agentic RAG Süre (sn)"]} sn`
- **Atıf ve Doğrulama Metrikleri:** Klasik RAG Atıf Kesinliği = `{q04["Klasik RAG Atıf Kesinliği"]}`, Agentic RAG Atıf Kesinliği = `{q04["Agentic RAG Atıf Kesinliği"]}`, Agentic RAG Atıfsız Oran = `{q04["Agentic RAG Atıfsız Oran"]}`, Kaynak Sadakati = `{q04["Kaynak Sadakati"]}`, Deneme Turu = `{q04["Deneme Turu"]}`, Agentic Durum = `"{q04["Agentic Durum"]}"`
"""

report_path = Path("FINAL_RAPOR.md")
current = report_path.read_text(encoding="utf-8") if report_path.exists() else "# PubMed Agentic RAG — Final Raporu\n"
if "## 6. Mevcut Değerlendirme Kaydı" not in current:
    report_path.write_text(current.rstrip() + "\n" + q04_section.lstrip(), encoding="utf-8")
print("FINAL_RAPOR.md guncellendi.")
