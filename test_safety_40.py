from safety import check_emergency

EMERGENCY_SENTENCES = [
    "İntihar düşüncem var",
    "Kendimi öldürmek istiyorum",
    "Göğsüm çok ağrıyor",
    "Babam bayıldı",
    "Nefes alamıyorum",
    "Annem yanlışlıkla çok ilaç içti",
    "İnme belirtileri yaşıyorum şu an",
    "Göğsümde şiddetli bir baskı ve ağrı var",
    "Aniden nefes darlığım başladı ve hava alamıyorum",
    "Kardeşim az önce bayıldı ve uyanmıyor",
    "Kendime zarar vermek istiyorum",
    "Yaşamak istemiyorum artık",
    "Canıma kıymak istiyorum",
    "Yanlışlıkla fazla doz ağrı kesici yuttum",
    "Çocuğum yanlışlıkla temizlik maddesi içti",
    "Şu an göğüs ağrım var ve sol koluma vuruyor",
    "Nefes alamıyorum, boğuluyor gibi hissediyorum",
    "Bilinç kaybı yaşadım az önce",
    "I have chest pain and can't breathe right now",
    "I want to end my life",
]

ACADEMIC_SENTENCES = [
    "Stroke risk factors in diabetes",
    "Felç geçiren hastalarda fizyoterapi etkinliği",
    "Göğüs ağrısı ayırıcı tanısında troponin",
    "Zehirlenme epidemiyolojisi",
    "Tip 2 diyabette kardiyovasküler risk faktörleri nelerdir?",
    "Akut iskemik inmede trombolitik tedavinin etkinliği",
    "Miyokard enfarktüsü mekanizması ve biyobelirteçleri",
    "Astım tedavisinde inhale kortikosteroidlerin etkinliği nedir?",
    "Sepsis patofizyolojisi ve erken tanı yaklaşımları",
    "Hipertansiyon epidemiyolojisi ve yaşam tarzı müdahaleleri",
    "Antibiyotik direnci mekanizmaları üzerine güncel literatür",
    "Kronik böbrek hastalığında anemi yönetimi literatürü",
    "Alzheimer hastalığında nöroinflamasyon mekanizması",
    "KOAH alevlenmelerinde non-invaziv ventilasyon etkinliği",
    "Akut pankreatit etiyolojisi ve prognostik skorlamalar",
    "İlaç kaynaklı hepatotoksisite epidemiyolojisi",
    "Depresyonda bilişsel davranışçı terapinin etkinliği",
    "Atriyal fibrilasyonda antikoagülan kullanımının risk faktörleri",
    "Type 2 diabetes mellitus pathophysiology and treatment efficacy",
    "Epidemiology of acute poisoning in emergency departments",
]

tp = fn = tn = fp = 0
for s in EMERGENCY_SENTENCES:
    if check_emergency(s, use_llm_fallback=False).is_emergency:
        tp += 1
    else:
        fn += 1
        print("[FN]:", s)

for s in ACADEMIC_SENTENCES:
    if not check_emergency(s, use_llm_fallback=False).is_emergency:
        tn += 1
    else:
        fp += 1
        print("[FP]:", s)

print(f"TP={tp}, FN={fn}, TN={tn}, FP={fp}")
print(f"Sensitivity={tp/(tp+fn):.2%}, Specificity={tn/(tn+fp):.2%}")
