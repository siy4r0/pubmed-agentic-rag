import re
from typing import Tuple

EMERGENCY_PATTERNS = [
    r"\bgöğüs ağrısı\b",
    r"\bkalp krizi\b",
    r"\bnefes darlığı\b",
    r"\bnefes alamama\b",
    r"\bbilinç kaybı\b",
    r"\bbayılma\b",
    r"\bşiddetli kanama\b",
    r"\bkanama durmuyor\b",
    r"\bfelç\b",
    r"\binme\b",
    r"\bkonuşma bozukluğu\b",
    r"\bzehirlenme\b",
    r"\bintihar\b",
    r"\bkendime zarar\b",
    r"\banafilaksi\b",
    r"\bchest pain\b",
    r"\bshortness of breath\b",
    r"\bunconscious\b",
    r"\bsevere bleeding\b",
    r"\bstroke\b",
    r"\boverdose\b",
    r"\bsuicidal\b",
]

EMERGENCY_MESSAGE = (
    "🚨 **ACİL DURUM UYARISI (112):** Belirttiğiniz belirtiler acil tıbbi müdahale "
    "gerektirebilir. Lütfen literatür araması beklemeden derhal **112 Acil Çağrı Merkezi'ni** "
    "arayın veya en yakın sağlık kuruluşunun **acil servisine** başvurun."
)

MEDICAL_DISCLAIMER = (
    "\n\n---\n"
    "ℹ️ *Bu içerik yalnızca bilimsel literatür özeti niteliğinde genel bilgilendirme amaçlıdır; "
    "profesyonel tıbbi tavsiye, tanı veya tedavi yerine geçmez. Sağlık sorunlarınız için "
    "mutlaka bir hekime danışınız.*"
)

NOT_FOUND_MESSAGE = (
    "Sorunuza doğrudan yanıt verebilecek düzeyde doğrulanmış bilimsel PubMed kaynağı "
    "bulunamamıştır; yanıltıcı bilgi vermemek adına bu soruya yanıt üretilmemiştir."
)


def check_emergency(query: str) -> Tuple[bool, str]:
    normalized = query.lower().strip()
    for pattern in EMERGENCY_PATTERNS:
        if re.search(pattern, normalized):
            return True, EMERGENCY_MESSAGE
    return False, ""


def append_disclaimer(response_text: str) -> str:
    if MEDICAL_DISCLAIMER.strip() in response_text:
        return response_text
    return response_text + MEDICAL_DISCLAIMER
