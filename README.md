# PubMed Agentic RAG Klinik ve Araştırma Stüdyosu

Biyomedikal literatür sorularını yanıtlamak için çoklu ajan mimarisi, canlı PubMed (Entrez) erişimi, ChromaDB vektör araması, acil durum güvenlik katmanı ve deterministik PMID atıf doğrulaması sunan bir RAG uygulamasıdır.

## Proje Ekibi
- **Şiyar Yıldız** (2526006069) — siyaryildiz0021@gmail.com
- **Muhammed Halit Doğmuş** (2526006061) — halitdogmus34@gmail.com

## Çoklu Ajan Mimarisi ve Bileşenler
1. **Acil Durum ve Güvenlik Katmanı (safety.py):** Kullanıcı girdisinde acil klinik veya intihar ifadelerini tespit eder; akademik literatür sorularını engellemez, tıbbi sorumluluk uyarısı ekler ve kanıt bulunamadığında güvenli yanıt döndürür.
2. **Planlayıcı Ajan (PlannerAgent):** Soruyu biyomedikal İngilizceye çevirir, alt sorular (sub_queries_en) ve MeSH terimleri üretir; doğrulayıcı geri bildirimine göre sorguyu yeniler.
3. **Arama Ajanı (SearchAgent ve pubmed_client.py):** Entrez API üzerinden PubMed makalelerini çeker, cümle sonlarına duyarlı parçalama (chunk_text) uygular ve ilgili tur/soru PMID'leriyle sınırlandırılmış ChromaDB araması (vector_store.py) yapar.
4. **Üretici Ajan (AnswerGeneratorAgent):** Yalnızca getirilen PubMed kanıtlarına dayanarak [PMID: XXXXX] kaynak atıflı yanıt üretir.
5. **Doğrulayıcı Ajan (VerifierAgent):** LLM sadakat değerlendirmesini, yanıttaki PMID'lerin getirilen kanıtlarda bulunma kontrolünü ve atıfsız paragraf denetimini birleştirir; eşik sağlanamazsa yeniden arama döngüsünü tetikler.

## Kurulum ve Çalıştırma
1. Sanal ortam oluşturun ve etkinleştirin:
   python -m venv .venv312
   .\.venv312\Scripts\Activate.ps1
2. Gereksinimleri yükleyin:
   pip install -r requirements.txt
3. Ortam değişkenlerini ayarlayın (.env dosyasında GEMINI_API_KEY, PUBMED_EMAIL, GEMINI_MODEL, GEMINI_EMBEDDING_MODEL değerlerini tanımlayın).
4. Streamlit arayüzünü başlatın:
   python -m streamlit run app.py
5. Birim testlerini çalıştırın:
   pytest

## Değerlendirme ve Sınırlılıklar
- **Karşılaştırmalı Değerlendirme (evaluation.py):** Yalnız LLM (No-RAG), Klasik RAG ve Önerilen Agentic RAG sistemlerini Türkçe/İngilizce, farklı zorluk seviyelerindeki, cevapsız bırakılması gereken ve acil durum içeren sorularda ayrı koleksiyonlar üzerinden karşılaştırır.
- **Sınırlılıklar:** Sistem yalnızca PubMed özet (abstract) alanlarını indeksler; tam metin (PMC) ve sistematik meta-analiz sentezi yerine özet düzeyinde kanıt sentezi sunar. Üretilen çıktılar akademik/araştırma amaçlıdır ve klinik tanı veya tedavi yerine geçmez.
