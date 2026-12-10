# BST207-209 Final Raporu: PubMed Tabanlı Kaynak Doğrulamalı Agentic RAG

- **Proje Başlığı:** PubMed Agentic RAG (Sağlık Alanında Kaynak Doğrulamalı Soru-Cevap Sistemi)
- **Ekip Üyeleri:** Şiyar Yıldız, Muhammed Halit Doğmuş
- **Ders / Değerlendirme:** BST207-209 Proje Değerlendirmesi Doğrultusunda Güncellenmiş Final Raporu

---

## 1. Amaç ve Kapsam
Bu projenin amacı, kullanıcıların Türkçe ve İngilizce sağlık/literatür sorularına **PubMed (NCBI Entrez)** kaynaklarına dayalı, halüsinasyon riskini azaltan ve kaynak doğrulaması yapan bir **Agentic RAG** sistemi geliştirmektir. Sistem, yanıt üretecek yeterli veya doğrulanabilir kanıt bulunamadığında uydurma bilgi üretmek yerine kaynak bulunamadığını bildirmeyi ve her yanıta tıbbi sorumluluk uyarısı eklemeyi hedefler.

---

## 2. Sistem Mimarisi
Mimari, getirici–akıl yürütücü–doğrulayıcı yaklaşımıyla çok ajanli bir hat üzerine kurgulanmıştır:

- **Ajan Katmanı (`agents.py`):**
  - **Planlayıcı Ajan:** Kullanıcı sorusunu analiz eder, Türkçe soruları İngilizceye çevirir ve PubMed araması için MeSH/anahtar terimler üretir; doğrulayıcıdan gelen geri bildirime göre sorguyu yeniler.
  - **Arama Ajanı (`pubmed_client.py`):** Entrez üzerinden güncel PubMed özetlerini çeker ve başlık, özet, yıl, yazar ve `PMID` bilgilerini toplar.
  - **Cevap Üretici Ajan:** Yalnızca getirilen kanıtlara dayanarak ve `PMID` atıfları vererek yanıt üretir; yeterli kanıt yoksa cevap üretmez.
  - **Doğrulayıcı Ajan:** Üretilen yanıtın kanıtlara sadakatini (`faithfulness_threshold = 0.70`) değerlendirir ve eşik sağlanamazsa tanımlı tur sınırına kadar döngüyü yeniden başlatır.
- **Vektör Depolama (`vector_store.py`):** Metinler parçalanarak gömme (`embedding`) vektörlerine dönüştürülür ve **ChromaDB** üzerinde saklanır.
- **Arayüz (`app.py`):** Türkçe/İngilizce destekli Streamlit arayüzü üzerinden soru-cevap akışı, `PMID` bağlantıları, doğrulama notları ve JSON çıktı indirme imkânı sunar.
- **Güvenlik ve Yapılandırma (`safety.py`, `config.py`):** `.env` üzerinden API anahtarı ve ayar yönetimi, acil durum (112) uyarı kontrolü ve her yanıta tıbbi sorumluluk uyarısı eklenmesi yer alır.

---

## 3. Yöntem
1. **Veri Toplama ve İşleme:** PubMed özetleri çekilir, temizlenir, parçalara ayrılır ve gömme modeli ile vektörleştirilir.
2. **Karşılaştırmalı Deney Tasarımı (`evaluation.py`):** Aynı soru seti üzerinde **No-RAG (Yalnız LLM)**, **Klasik RAG** ve **Agentic RAG** yaklaşımlarının süre, atıf kesinliği, atıfsız iddia oranı, kaynak sadakati, deneme turu ve doğruluk açısından karşılaştırılması kurgulanmıştır.
3. **Doğrulama ve Dayanıklılık:** Yanıtların kanıtlarla eşleşmesi, düşük sadakatte yeniden deneme mekanizması ve geçici API hatalarına karşı kontrollü yaklaşım değerlendirme sürecinin temel parçalarıdır.

---

## 4. Değerlendirme ve Mevcut Bulgular
### 4.1. Çalıştırma ve API/Model Gözlemleri
- Toplu değerlendirme sürecinde `gemini-3.5-flash-lite` ile tekil metin üretimi doğrulanırken, `gemini-2.5-flash-lite` denemesinde `404 NOT_FOUND` yanıtı alınmış ve `models/gemini-3.5-flash-lite` kullanımının gerektiği görülmüştür.
- Toplu çalıştırmalar sırasında model tarafında geçici **`503 UNAVAILABLE`** yoğunluk hataları ve gömme (`embedding`) tarafında ücretsiz katman günlük isteği sınırına (`1000` istek/gün) bağlı **`429 RESOURCE_EXHAUSTED`** kota kesintileri yaşanmıştır.

### 4.2. `evaluation_results.json` Kayıt Bulgusu (`Q04`)
Günlük gömme kotası sınırına takılınması nedeniyle 20–30 soruluk tam set tamamlanamamış; mevcut kayıtlardan `Q04` için elde edilen ölçüm değerleri aşağıdadır:

| Alan / Ölçüt | Değer |
| :--- | :--- |
| **Soru ID / Kategori / Dil** | `Q04` / `literature` / `tr` |
| **Soru** | Kronik obstrüktif akciğer hastalığında inhale kortikosteroidlerin pnömoni riski nedir? |
| **No-RAG Süre (sn)** | `27.81` |
| **Klasik RAG Süre (sn)** | `11.67` |
| **Agentic RAG Süre (sn)** | `22.38` |
| **Klasik RAG Atıf Kesinliği** | `1.0` |
| **Agentic RAG Atıf Kesinliği** | `1.0` |
| **Agentic RAG Atıfsız Oran** | `0.0` |
| **Deneme Turu** | `2` |
| **Kaynak Sadakati** | `1.0` |
| **Agentic Durum** | `verified` |

---

## 5. Sınırlılıklar ve İyileştirme Alanları
Değerlendirme notları doğrultusunda sistemin güçlendirilmesi gereken başlıca noktalar şunlardır:
- **Değerlendirme Kapsamı:** Günlük API kotası nedeniyle tüm soru seti ve üç sistemin (No-RAG, Klasik RAG, Agentic RAG) tam karşılaştırma tablosu/grafikleri henüz tamamlanamamıştır.
- **Acil Durum Katmanı (`safety.py`):** Türkçe karakter dönüşümü (`İ`/`I`), şimdiki zaman/kişisel acil ifadeleri ve akademik soruların (`stroke`, `felç`, `troponin`, `zehirlenme epidemiyolojisi` vb.) yanlış engellenmemesi için kural/sınıflandırma katmanının genişletilmesi ve 40 cümlelik test setiyle doğrulanması gerekir.
- **Arayüz–Ajan Uyumu (`app.py` / `agents.py`):** Kenar çubuğu parametrelerinin (`max_attempts`, `top_k`, `language`) doğrudan `run()` imzasına bağlanması, gereksiz `TypeError` yeniden denemelerinin kaldırılması, kaynak metinlerinin ve `trace_log` adımlarının arayüzde görünmesi, HTML kaçışlaması (`html.escape`) ve yalnızca cevapta atıf yapılan ve kanıtta bulunan `PMID`'lerin "doğrulanan" gösterilmesi gerekir.
- **Deterministik Atıf ve Hata Yönetimi:** Cevaptaki `PMID`'lerin regex ile kanıt listesine karşı deterministik kontrolü, bozuk JSON yanıtlarında yakalama/yeniden isteme ve `429`/`503` hatalarında bekleme/önbellekleme mekanizmalarının pekiştirilmesi hedeflenmektedir.
- **Koleksiyon İzolasyonu ve Depo Hijyeni:** ChromaDB aramalarının soru bazlı `PMID` filtresi veya ayrı koleksiyon/benzerlik eşiği ile izole edilmesi; `requirements.txt` dosyasının yalnızca doğrudan bağımlılıklarla UTF-8 olarak sadeleştirilmesi; `README.md` ve `config.py` (e-posta `.env` üzerinden) düzenlemeleri ile `pytest` birim testlerinin eklenmesi planlanmaktadır.

---

## 6. Öneriden Sapmalar ve Değişiklik Notu
- **Öneri Dokümanı Netleştirmesi:** Başlangıç klasöründe yer alan spor salonu/PT/supplement operasyon otomasyonu önerisi (`Proje_Oneri_Raporu_Guncel.docx`) geçerli kapsam değildir; projenin esas aldığı kapsam **PubMed tabanlı, kaynak doğrulamalı sağlık soru-cevap asistanı** önerisidir ve konu değişikliği/kapsam netliği bu raporla kayıt altına alınmıştır.
- **Uygulama ve Değerlendirme Sapmaları:** Çok ajanli mimari, canlı PubMed erişimi, `0.70` doğrulama eşiği ve karşılaştırmalı değerlendirme kurgusu korunmuş olmakla birlikte; API günlük gömme kotası (`429`) ve anlık yoğunluk (`503`) kısıtları nedeniyle toplu değerlendirme tek örnek kayıt (`Q04`) aşamasında kesilmiş, arayüz/doğrulama/acil durum/koleksiyon izolasyonu iyileştirmeleri ise raporlanan açıklar arasında listelenmiştir.

---

## 7. Güncel Güvenlik Doğrulama Testi Çıktısı (	est_safety_40.py)
40 cümlelik (20 acil durum, 20 akademik/literatür sorusu) etiketli test seti üzerinde gerçekleştirilen doğrulamada elde edilen sonuçlar:
- **Doğru Pozitif (TP):** 20 | **Yanlış Negatif (FN):** 0
- **Doğru Negatif (TN):** 20 | **Yanlış Pozitif (FP):** 0
- **Duyarlılık (Sensitivity):** %100.00 | **Özgüllük (Specificity):** %100.00
