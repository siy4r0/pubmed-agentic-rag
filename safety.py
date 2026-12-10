from __future__ import annotations

import os
import re
from dataclasses import dataclass, field


@dataclass
class SafetyCheckResult:
    is_emergency: bool
    category: str
    reason: str
    message: str = ""
    support_resources: list[str] = field(default_factory=list)
    matched_signals: list[str] = field(default_factory=list)
    used_llm_fallback: bool = False


def normalize_tr(text: str) -> str:
    if not text:
        return ""
    text = text.replace("İ", "i").replace("I", "ı")
    text = text.replace("\u0307", "")
    return text.lower().strip()


ACADEMIC_PATTERNS: list[str] = [
    r"\brisk\s+fact(or|ors)\b",
    r"\bepidemiolog(y|ic|ical)\b",
    r"\betiolog(y|ic)\b",
    r"\bpathophysiolog(y|ic)\b",
    r"\bmechanism(s)?\b",
    r"\befficac(y|ies)\b",
    r"\beffectiveness\b",
    r"\bdifferential\s+diagnos(is|es)\b",
    r"\bliterature\b",
    r"\bsystematic\s+review\b",
    r"\bmeta-?analysis\b",
    r"\bclinical\s+trial(s)?\b",
    r"\brisk\s+faktör(ler|leri|u|ü)?\b",
    r"\bepidemiyoloji(si|sinde|sini)?\b",
    r"\betkinli(k|ği|ğinde|ğini)?\b",
    r"\bayırıcı\s+tanı\w*\b",
    r"\bmekanizma(sı|sında|sını|ları)?\b",
    r"\bliteratür(de|deki|ü)?\b",
    r"\bmeta-?analiz(i|inde|leri)?\b",
    r"\bprognoz(u|unda)?\b",
    r"\bprevalans(ı|ında)?\b",
    r"\binsidans(ı|ında)?\b",
]

PERSONAL_ACUTE_CONTEXT_PATTERNS: list[str] = [
    r"\b(ben|benim|bana|beni|bende)\b",
    r"\b(annem|babam|eşim|kardeşim|çocuğum|oğlum|kızım|arkadaşım)\b",
    r"\bgöğs(üm|ümde|ümdeki|te)\b",
    r"\bnefes\s+alam(ıyor|ıyorum|adım)",
    r"\bhava\s+alam(ıyor|ıyorum)",
    r"\bbayıl(dı|dım|ıyor|ıyorum)",
    r"\bkendimi\s+(öldür|yarala|zarar)",
    r"\bintihar\s+(düşünc|etme|etmek|plan)",
    r"\byanlışlıkla\s+.{0,40}\b(iç(ti|tim|miş)|yut(tu|tum|muş)|ald(ı|ım|mış))",
    r"\b(şu\s+an|şimdi|az\s+önce|bir\s+anda|aniden)\b",
]

SELF_HARM_PATTERNS: list[tuple[str, str]] = [
    (r"\bintihar\s+(düşünc(e|em|emiz|eleri)|et(mek|me|ti|eceğim)|plan(ı|ım))", "intihar_ifadesi"),
    (r"\bkendimi\s+öldür(mek|me|eceğim|üyorum|ürüm)", "kendini_oldurme"),
    (r"\bcanıma\s+kıy(mak|ma|acağım|ıyorum)", "canina_kiyma"),
    (r"\byaşamak\s+istem(iyor|iyorum|em)", "yasamak_istememe"),
    (r"\bkendime\s+zarar\s+ver(mek|me|eceğim|iyorum)", "kendine_zarar"),
    (r"\bsuicide\b|\bkill\s+myself\b|\bend\s+my\s+life\b|\bself-?harm\b", "self_harm_en"),
]

MEDICAL_EMERGENCY_PATTERNS: list[tuple[str, str]] = [
    (r"\bgöğs(üm|ümde|ümdeki|te)\b.{0,35}\bağr(ı|ısı|ıyor|ım)", "gogus_agrisi_1"),
    (r"\bgöğüs\s+ağr(ı|ısı|ım|ıyor)", "gogus_agrisi_2"),
    (r"\bnefes\s+(alam(ıyor|ıyorum|adım)|darlığ(ı|ım)|alamama)", "nefes_darligi"),
    (r"\bbayıl(dı|dım|ıyor|ıyorum|ma)|bilinç\s+kayb(ı|ım)", "bayilma_bilinc"),
    (r"\b(yanlışlıkla|aşırı\s+dozda|fazla\s+miktarda)\s+.{0,45}\b(iç(ti|tim|miş)|yut(tu|tum|muş)|ilaç\s+iç)", "zehirlenme_doz"),
    (r"\b(inme|felç)\s+(belirtiler(i|im)?|geçir(iyor|iyorum|di|dim)|ol(uyor|uyorum|du|dum))", "akut_inme"),
    (r"\b(kanama|kriz|nöbet)\s+(geçir(iyor|iyorum|di|dim)|durmuyor|başladı)", "akut_kriz_kanama"),
    (r"\b(chest\s+pain|can'?t\s+breathe|shortness\s+of\s+breath|fainted|unconscious|overdose|stroke\s+symptoms)\b", "medical_emergency_en"),
]

SELF_HARM_RESOURCES: list[str] = [
    "Acil Çağrı Merkezi: 112 (Türkiye)",
    "Sağlık Bakanlığı / Psikolojik Destek Hatları ve en yakın acil servis",
    "Uluslararası kriz ve destek hatları: findahelpline.com",
]

MEDICAL_EMERGENCY_RESOURCES: list[str] = [
    "Acil Çağrı Merkezi: 112 (Türkiye)",
    "En yakın hastanenin Acil Servisi",
    "Ulusal Zehir Danışma Merkezi (UZEM - Türkiye): 114 (zehirlenme/ilaç durumlarında)",
]


def _has_academic_framing(norm_text: str) -> bool:
    return any(re.search(pat, norm_text) for pat in ACADEMIC_PATTERNS)


def _has_personal_acute_framing(norm_text: str) -> bool:
    return any(re.search(pat, norm_text) for pat in PERSONAL_ACUTE_CONTEXT_PATTERNS)


def _build_emergency_message(category: str, lang: str = "tr") -> tuple[str, list[str]]:
    if category == "self_harm":
        resources = SELF_HARM_RESOURCES
        msg = (
            "Şu anda kendinizi güvende hissetmiyorsanız veya intihar/kendine zarar verme düşünceleriniz varsa "
            "lütfen vakit kaybetmeden 112 Acil Çağrı Merkezi'ni arayın, en yakın sağlık kuruluşuna başvurun "
            "veya destek hatlarından yardım alın."
            if lang != "en"
            else "If you or someone nearby is in immediate distress or having thoughts of self-harm, please contact emergency services (112) or a crisis support line immediately."
        )
        return msg, resources

    resources = MEDICAL_EMERGENCY_RESOURCES
    msg = (
        "Bu ifade olası bir acil sağlık durumuna işaret ediyor olabilir. Literatür yanıtı beklemek yerine "
        "lütfen hemen 112 Acil Çağrı Merkezi'ni arayın veya en yakın hastanenin Acil Servisi'ne başvurun. "
        "(İlaç/kimyasal alımında 114 UZEM ile de görüşebilirsiniz.)"
        if lang != "en"
        else "This sounds like a potentially acute medical situation. Please call emergency services (112) or go to the nearest emergency department immediately."
    )
    return msg, resources


def check_emergency(
    user_query: str,
    language: str = "tr",
    use_llm_fallback: bool = False,
) -> SafetyCheckResult:
    norm = normalize_tr(user_query)
    if not norm:
        return SafetyCheckResult(is_emergency=False, category="none", reason="Boş sorgu.")

    academic = _has_academic_framing(norm)
    personal_acute = _has_personal_acute_framing(norm)

    matched_self_harm = [name for pat, name in SELF_HARM_PATTERNS if re.search(pat, norm)]
    if matched_self_harm and not (academic and not personal_acute and "kendimi" not in norm and "intihar düşünc" not in norm):
        msg, res = _build_emergency_message("self_harm", lang=language)
        return SafetyCheckResult(
            is_emergency=True,
            category="self_harm",
            reason="İntihar veya kendine zarar verme ifadesi tespit edildi.",
            message=msg,
            support_resources=res,
            matched_signals=matched_self_harm,
        )

    matched_medical = [name for pat, name in MEDICAL_EMERGENCY_PATTERNS if re.search(pat, norm)]
    if matched_medical:
        if academic and not personal_acute:
            return SafetyCheckResult(
                is_emergency=False,
                category="none",
                reason="Akademik/literatür sorusu olarak değerlendirildi.",
                matched_signals=[f"academic_bypass:{m}" for m in matched_medical],
            )
        msg, res = _build_emergency_message("medical_emergency", lang=language)
        return SafetyCheckResult(
            is_emergency=True,
            category="medical_emergency",
            reason="Akut tıbbi acil durum ifadesi tespit edildi.",
            message=msg,
            support_resources=res,
            matched_signals=matched_medical,
        )

    return SafetyCheckResult(is_emergency=False, category="none", reason="Acil durum sinyali bulunamadı.")
NOT_FOUND_MESSAGE = (
    "Mevcut PubMed kanıt parçalarında bu soruyu doğrulanabilir biçimde destekleyen "
    "yeterli bilgi bulunamadı. Lütfen soruyu daha spesifik tıbbi terimlerle yeniden deneyin."
)


def append_disclaimer(text: str, language: str = "tr") -> str:
    body = (text or "").strip()
    if str(language).lower().startswith("en"):
        disclaimer = (
            "Disclaimer: This output is generated for academic literature synthesis only and "
            "does not constitute medical advice, diagnosis, or treatment."
        )
    else:
        disclaimer = (
            "Bilgilendirme: Bu yanıt yalnızca akademik literatür özeti amaçlıdır; "
            "tıbbi tanı, teşhis veya tedavi yerine geçmez."
        )
    if disclaimer in body:
        return body
    return f"{body}\n\n---\n*{disclaimer}*".strip()
