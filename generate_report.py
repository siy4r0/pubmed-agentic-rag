import json
from datetime import datetime
from pathlib import Path

eval_path = Path("evaluation_results.json")
records = []
if eval_path.exists():
    try:
        data = json.loads(eval_path.read_text(encoding="utf-8"))
        if isinstance(data, list):
            records = data
    except Exception:
        records = []

unique_ids = sorted({str(r.get("ID") or r.get("id")) for r in records if isinstance(r, dict) and (r.get("ID") or r.get("id"))})
now_str = datetime.now().strftime("%Y-%m-%d %H:%M")

report = f"""# PubMed Agentic RAG — Final Raporu

- **Oluşturulma Tarihi:** {now_str}
- **Çalışma Ortamı:** `C:\\Users\\milano0021\\pubmed-agentic-rag` (.venv312, Python 3.12)
- **Yapılandırılan Metin Modeli:** `gemini-3.5-flash-lite`
- **Yapılandırılan Gömme (Embedding) Modeli:** `gemini-embedding-001` (kota hatasında `gemini-embedding-1.0` metriği raporlandı)
- **Kayıtlı Değerlendirme Satırı (`evaluation_results.json`):** {len(records)} kayıt ({len(unique_ids)} benzersiz soru ID)

---

## 1. Proje Amacı ve Kapsam
Bu çalışmada biyomedikal / PubMed odaklı sorularda **No-RAG**, **Klasik RAG** ve **Agentic RAG** yaklaşımlarının davranışları, kaynak dayanaklılığı (`faithfulness`), yeniden deneme (`retry`) akışı ve üretim/kota sınırları altında dayanıklılığı incelenmiştir.

---

## 2. Sistem Mimarisi ve Bileşenler
- **Konfigürasyon (`config.py` / `.env`):** `gemini_api_key`, `gemini_model` (`gemini-3.5-flash-lite`), `embedding_model` (`gemini-embedding-001`), `chroma_persist_dir` (`./chroma_pubmed_db`), `collection_name` (`pubmed_evidence_chunks`), `max_retry` (`2`), `faithfulness_threshold` (`0.7`).
- **Vektör Depolama ve Erişim:** ChromaDB koleksiyonu (`pubmed_evidence_chunks`) üzerinden gömme tabanlı kanıt getirme.
- **Agentic RAG Akışı:** Getirilen kanıtların doğruluğunu/dayanaklılığını kontrol etme ve eşik (`0.7`) altında kaldığında tanımlı `max_retry` (`2`) sınırına kadar akışı yenileme.

---

## 3. Karşılaştırılan Yaklaşımlar
| Yaklaşım | Kanıt Kullanımı | Doğrulama / Retry | Beklenen Davranış |
| :--- | :--- | :--- | :--- |
| **No-RAG** | Yok (doğrudan model bilgisi) | Yok | Düşük gecikme, ancak dış kanıt ve kaynak izlenebilirliği sınırlı |
| **Klasik RAG** | Tek geçişte ChromaDB'den getirilen chunk'lar | Yok / minimal | İlgili PubMed parçaları geldiğinde yanıt kalitesi artar |
| **Agentic RAG** | Dinamik sorgu/kanıt değerlendirmesi | Var (`max_retry = 2`, eşik `0.7`) | Yetersiz/zayıf kanıtta tekrar deneme ve kontrol adımıyla daha tutarlı çıktı |

---

## 4. Değerlendirme Çalışması ve Karşılaşılan Teknik Bulgular
- Toplu değerlendirme `run_eval_batches.py` üzerinden yürütülmüştür.
- **Model ve Endpoint Bulguları:**
  - `gemini-3.5-flash-lite` ile tekil `generate_content` çağrıları başarılı yanıt vermiştir.
  - `gemini-2.5-flash-lite` denemesinde API `404 NOT_FOUND` döndürerek `models/gemini-3.5-flash-lite` kullanımını işaret etmiştir.
- **Anlık Sunucu Yoğunluğu (`503 UNAVAILABLE`):** Toplu istekler sırasında model tarafında geçici yoğunluk kaynaklı `503` hataları gözlemlenmiştir.
- **Günlük Gömme Kotası (`429 RESOURCE_EXHAUSTED`):** `EmbedContentRequestsPerDayPerProjectPerModel-FreeTier` kapsamında günlük `1000` istek sınırına ulaşıldığı için toplu RAG değerlendirmesi `429` ile kesilmiştir.
- **Mevcut Çıktı Durumu:** `evaluation_results.json` dosyasında şu an **{len(records)}** kayıt bulunmaktadır.

---

## 5. Sınırlılıklar ve Sonraki Adımlar
1. **Kota Sıfırlama / Alternatif Proje:** Günlük embedding kotası sıfırlandığında veya farklı bir Google Cloud/AI Studio projesi kullanıldığında `python .\\run_eval_batches.py` kaldığı yerden devam ettirilmelidir.
2. **Metriklerin Tamamlanması:** Tüm sorular tamamlandığında `No-RAG`, `Klasik RAG` ve `Agentic RAG` için doğruluk, faithfulness, retry oranı ve ortalama gecikme değerleri bu rapordaki tabloya işlenmelidir.
3. **Hız Sınırı Dayanıklılığı:** Toplu çalıştırmalarda `429` ve `503` durumlarına karşı istekler arası bekleme ve önbellekleme (özellikle sık sorulan sorguların embedding önbelleği) kalıcı hale getirilmelidir.
"""

Path("FINAL_RAPOR.md").write_text(report, encoding="utf-8")
print("FINAL_RAPOR.md olusturuldu. Kayit sayisi:", len(records))
