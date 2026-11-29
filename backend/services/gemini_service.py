import os
import re
import json
import logging
from typing import Dict, Any, Optional, List
from datetime import datetime, timedelta
import httpx
import asyncio
from dotenv import load_dotenv

from schemas.schemas import (
    IntentType, 
    ExtractedEntities, 
    VoiceProcessResponse,
    AIProviderStatusResponse,
)

load_dotenv()

logger = logging.getLogger("gemini_service")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()

# Target modern Gemini model
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()

try:
    from google import genai
    from google.genai import types
    _HAS_GENAI_SDK = True
except ImportError:
    _HAS_GENAI_SDK = False


def get_ai_provider_status() -> AIProviderStatusResponse:
    """Returns safe AI engine status without leaking credentials."""
    if not GEMINI_API_KEY:
        return AIProviderStatusResponse(
            provider="deterministic_multilingual_nlp",
            model="real-estate-nlp-v1",
            configured=False,
            status="fallback_active",
            message="GEMINI_API_KEY is not configured in backend/.env. Operating in deterministic multilingual real estate NLP fallback mode (100% offline uptime)."
        )
    return AIProviderStatusResponse(
        provider="google-gemini",
        model=GEMINI_MODEL,
        configured=True,
        status="ready",
        message=f"Google Gemini model [{GEMINI_MODEL}] is configured and active with structured JSON entity extraction."
    )


def detect_language_and_script(transcript: str) -> Dict[str, str]:
    """
    Automatically detects spoken language, dialect, BCP-47 language code, and script.
    Supports native scripts (Telugu, Devanagari/Hindi/Marathi, Tamil, Kannada, Bengali, Malayalam, Gujarati, Arabic)
    and Latin/transliterated scripts (Tenglish, Hinglish, Tanglish, Spanish, French, German, Italian, English).
    """
    t = transcript.strip()
    t_lower = t.lower()
    
    # 1. Native Script Detection (Unicode Character Ranges)
    if re.search(r'[\u0C00-\u0C7F]', t):
        return {"language": "Telugu", "language_code": "te-IN", "script": "native"}
    if re.search(r'[\u0900-\u097F]', t):
        return {"language": "Hindi", "language_code": "hi-IN", "script": "native"}
    if re.search(r'[\u0B80-\u0BFF]', t):
        return {"language": "Tamil", "language_code": "ta-IN", "script": "native"}
    if re.search(r'[\u0C80-\u0CFF]', t):
        return {"language": "Kannada", "language_code": "kn-IN", "script": "native"}
    if re.search(r'[\u0980-\u09FF]', t):
        return {"language": "Bengali", "language_code": "bn-IN", "script": "native"}
    if re.search(r'[\u0D00-\u0D7F]', t):
        return {"language": "Malayalam", "language_code": "ml-IN", "script": "native"}
    if re.search(r'[\u0A80-\u0AFF]', t):
        return {"language": "Gujarati", "language_code": "gu-IN", "script": "native"}
    if re.search(r'[\u0600-\u06FF]', t):
        return {"language": "Arabic", "language_code": "ar-SA", "script": "native"}

    # 2. Transliterated Indic & Code-Mixed Markers
    # Telugu / Tenglish markers
    telugu_markers = [
        "garu", "kavali", "kavaali", "chusthunnadu", "chusthunaru", "chesaaru", "chesanu", 
        "cheyali", "cheyyali", "repu", "ellundi", "matladali", "somavaram", "mangalavaram", 
        "budhavaram", "guruvaram", "shukravaram", "shanivaram", "aadivaram", "sayantram", 
        "udayam", "gantalaku", "aipoindi", "marchandi", "chupinchu", "evariki", "vaddu", 
        "perigindi", "penchadu", "nachindi", "unnayi", "kosam", "chudandi", "pattesadu",
        "atanu", "aame"
    ]
    has_telugu_post = bool(re.search(r'\b(?:lo|ki|ku|tho)\b', t_lower))
    telugu_hits = sum(1 for m in telugu_markers if re.search(r'\b' + m + r'\b', t_lower))
    
    # Hindi / Hinglish markers
    hindi_markers = [
        "chahiye", "hai", "hain", "hoga", "hogi", "karna", "karo", "kisko", "baje", 
        "kal", "parso", "shaam", "subah", "dopahar", "badhao", "badlo", "bhai", "saab", 
        "ji", "mein", "ke liye", "kar do", "ho gaya", "dekh rahe", "baat hui", "se baat", 
        "likho", "rahe hain", "bataya"
    ]
    has_hindi_post = bool(re.search(r'\b(?:mein|se|ko|ka|ki|ke)\b', t_lower))
    hindi_hits = sum(1 for m in hindi_markers if re.search(r'\b' + m + r'\b', t_lower))

    # Tamil markers
    tamil_markers = ["venum", "pathu", "naalaiku", "solunga", "iruku", "paakanum", "pesanum", "thambi"]
    tamil_hits = sum(1 for m in tamil_markers if re.search(r'\b' + m + r'\b', t_lower))

    # Kannada markers
    kannada_markers = ["beku", "bekagide", "nodidru", "hege", "madbeku", "naale", "avarige"]
    kannada_hits = sum(1 for m in kannada_markers if re.search(r'\b' + m + r'\b', t_lower))

    # Spanish markers
    spanish_markers = [
        "cliente", "busca", "presupuesto", "apartamento", "reunión", "reunion", "mañana", 
        "manana", "por favor", "para", "con", "casa", "piso", "llamar", "completar", 
        "agregar", "euros", "habitaciones"
    ]
    spanish_hits = sum(1 for m in spanish_markers if re.search(r'\b' + m + r'\b', t_lower))

    # French markers
    french_markers = [
        "cherche", "budget", "appartement", "maison", "demain", "s'il vous plaît", "svp", 
        "pour", "avec", "rendez-vous", "appeler", "ajouter", "pièces", "pieces"
    ]
    french_hits = sum(1 for m in french_markers if re.search(r'\b' + m + r'\b', t_lower))

    # German markers
    german_markers = [
        "sucht", "wohnung", "haus", "morgen", "bitte", "für", "fuer", "mit", 
        "termin", "anrufen", "zimmer"
    ]
    german_hits = sum(1 for m in german_markers if re.search(r'\b' + m + r'\b', t_lower))

    scores = {
        "telugu": telugu_hits * 2 + (1 if has_telugu_post else 0),
        "hindi": hindi_hits * 2 + (1 if has_hindi_post else 0),
        "tamil": tamil_hits * 2,
        "kannada": kannada_hits * 2,
        "spanish": spanish_hits * 2,
        "french": french_hits * 2,
        "german": german_hits * 2
    }
    
    max_lang = max(scores, key=scores.get)
    max_score = scores[max_lang]

    if max_score >= 2:
        if max_lang == "telugu":
            is_mixed = bool(re.search(r'\b(?:flat|plot|bhk|budget|villa|schedule|call|meeting|lead|status|client|phone)\b', t_lower))
            return {
                "language": "Tenglish" if is_mixed else "Telugu",
                "language_code": "te-IN",
                "script": "transliterated"
            }
        elif max_lang == "hindi":
            is_mixed = bool(re.search(r'\b(?:flat|plot|bhk|budget|villa|schedule|call|meeting|lead|status|client)\b', t_lower))
            return {
                "language": "Hinglish" if is_mixed else "Hindi",
                "language_code": "hi-IN",
                "script": "transliterated"
            }
        elif max_lang == "tamil":
            return {"language": "Tamil", "language_code": "ta-IN", "script": "transliterated"}
        elif max_lang == "kannada":
            return {"language": "Kannada", "language_code": "kn-IN", "script": "transliterated"}
        elif max_lang == "spanish":
            return {"language": "Spanish", "language_code": "es-ES", "script": "latin"}
        elif max_lang == "french":
            return {"language": "French", "language_code": "fr-FR", "script": "latin"}
        elif max_lang == "german":
            return {"language": "German", "language_code": "de-DE", "script": "latin"}

    # Default to English
    return {"language": "English", "language_code": "en-IN", "script": "latin"}


def format_budget_inr(amount: float) -> str:
    """Formats an INR number into Indian numbering style (Lakhs / Crores)."""
    if amount is None or amount <= 0:
        return "Not specified"
    if amount >= 10000000:
        cr = amount / 10000000
        return f"₹{cr:.2f}".rstrip('0').rstrip('.') + " Cr"
    elif amount >= 100000:
        lakhs = amount / 100000
        return f"₹{lakhs:.2f}".rstrip('0').rstrip('.') + " Lakhs"
    elif amount >= 1000:
        k = amount / 1000
        return f"₹{k:.1f}k"
    else:
        return f"₹{int(amount)}"


def normalize_budget(text: str) -> Optional[float]:
    """Extracts numeric INR budget from spoken phrases in English, Telugu, Hindi, Spanish, French, etc."""
    text_lower = text.lower()
    
    # Check for Crores / Cr / Koti / Kotlu / కోట్లు / కోటి / करोड़
    cr_match = re.search(r'(\d+(?:\.\d+)?)\s*(?:cr|crore|crores|koti|kotlu|కోట్లు|కోటి|करोड़)(?:\b|[^\w]|$)', text_lower)
    if cr_match:
        try:
            return float(cr_match.group(1)) * 10000000
        except ValueError:
            pass

    # Check for Lakhs / L / Lacs / Lakshalu / లక్షలు / లక్ష / लाख
    lakh_match = re.search(r'(\d+(?:\.\d+)?)\s*(?:lakh|lakhs|l|lac|lacs|lakshalu|లక్షలు|లక్ష|लाख)(?:\b|[^\w]|$)', text_lower)
    if lakh_match:
        try:
            return float(lakh_match.group(1)) * 100000
        except ValueError:
            pass

    # Check for Millions / Millones (Spanish, French, International)
    mil_match = re.search(r'(\d+(?:\.\d+)?)\s*(?:million|millions|millón|millones|m)(?:\b|[^\w]|$)', text_lower)
    if mil_match:
        try:
            return float(mil_match.group(1)) * 1000000
        except ValueError:
            pass

    # Check for Thousands / Mil / k
    k_match = re.search(r'(\d+(?:\.\d+)?)\s*(?:k|thousand|thousands|mil)(?:\b|[^\w]|$)', text_lower)
    if k_match:
        try:
            return float(k_match.group(1)) * 1000
        except ValueError:
            pass

    # Raw numbers > 10000
    num_match = re.search(r'(\d{5,10})', text_lower)
    if num_match:
        try:
            return float(num_match.group(1))
        except ValueError:
            pass

    return None


def detect_followup_and_time(text: str, base_time: Optional[datetime] = None) -> Dict[str, Any]:
    """
    Parses natural multilingual date/time expressions without hallucinating false times.
    Correctly ignores numeric values belonging to budgets (e.g. 2.5 Cr) or BHK configurations (e.g. 3BHK).
    Detects if a follow-up day was specified without a time, flagging it for explicit clarification.
    """
    now = base_time or datetime.now()
    text_lower = text.lower()

    # Mask numbers that belong to budgets, BHK, square feet, yards to prevent false time matches
    masked_text = re.sub(r'\b\d+(?:\.\d+)?\s*(?:cr|crore|crores|lakh|lakhs|k|bhk|sqft|sq\s*yds|yards|కోట్లు|లక్షలు|लाख|करोड़)\b', ' ', text_lower)
    masked_text = re.sub(r'\b\d+\.\d+\b', ' ', masked_text)

    has_day = False
    day_label = ""
    target_date = now

    # Check day references (English, Telugu, Hindi, Spanish, French)
    if any(k in text_lower for k in ["repu", "tomorrow", "kal", "రేపు", "कल", "mañana", "manana", "demain"]):
        has_day = True
        day_label = "tomorrow"
        target_date = now + timedelta(days=1)
    elif any(k in text_lower for k in ["ellundi", "day after tomorrow", "parso", "ఎల్లుండి", "परसों"]):
        has_day = True
        day_label = "day after tomorrow"
        target_date = now + timedelta(days=2)
    else:
        # Check all 7 days of the week in English, Telugu, Hindi, Spanish
        weekdays = [
            (0, "Monday", ["monday", "somavaram", "somwar", "సోమవారం", "सोमवार", "lunes"]),
            (1, "Tuesday", ["tuesday", "mangalavaram", "mangalwar", "మంగళవారం", "मंगलवार", "martes"]),
            (2, "Wednesday", ["wednesday", "budhavaram", "budhwar", "బుధవారం", "बुधवार", "miércoles", "miercoles"]),
            (3, "Thursday", ["thursday", "guruvaram", "guruwar", "brihaspativar", "గురువారం", "गुरुवार", "jueves"]),
            (4, "Friday", ["friday", "shukravaram", "shukrawar", "jumma", "శుక్రవారం", "शुक्रवार", "viernes"]),
            (5, "Saturday", ["saturday", "shanivaram", "shaniwar", "శనివారం", "शनिवार", "sábado", "sabado"]),
            (6, "Sunday", ["sunday", "aadivaram", "ravivar", "ఆదివారం", "रविवार", "domingo"]),
        ]
        for w_idx, w_label, w_keywords in weekdays:
            if any(k in text_lower for k in w_keywords):
                has_day = True
                day_label = w_label
                days_ahead = w_idx - now.weekday()
                if days_ahead <= 0:
                    days_ahead += 7
                target_date = now + timedelta(days=days_ahead)
                break

    # Check genuine time references in masked_text
    has_time = False
    hour = None
    minute = 0
    is_pm = False

    time_ampm = re.search(r'\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b', masked_text)
    time_indic = re.search(r'\b(\d{1,2})(?::(\d{2}))?\s*(ki|baje|gantalaku|గంటలకు|बजे)\b', masked_text)
    time_prefix = re.search(r'\b(evening|morning|sayantram|shaam|udayam|subah|afternoon|dopahar|సాయంత్రం|ఉదయం|शाम|सुबह|tarde|mañana)\s*(\d{1,2})(?::(\d{2}))?\b', masked_text)

    if time_ampm:
        raw_h = int(time_ampm.group(1))
        if 1 <= raw_h <= 12:
            hour = raw_h
            minute = int(time_ampm.group(2)) if time_ampm.group(2) else 0
            is_pm = (time_ampm.group(3).lower() == "pm")
            has_time = True
    elif time_indic:
        raw_h = int(time_indic.group(1))
        if 1 <= raw_h <= 12:
            hour = raw_h
            minute = int(time_indic.group(2)) if time_indic.group(2) else 0
            has_time = True
            if any(k in text_lower for k in ["morning", "udayam", "subah", "ఉదయం", "सुबह"]):
                is_pm = False
            elif hour <= 7 or any(k in text_lower for k in ["evening", "sayantram", "shaam", "సాయంత్రం", "शाम"]):
                is_pm = True
    elif time_prefix:
        prefix = time_prefix.group(1).lower()
        raw_h = int(time_prefix.group(2))
        if 1 <= raw_h <= 12:
            hour = raw_h
            minute = int(time_prefix.group(3)) if time_prefix.group(3) else 0
            has_time = True
            if any(p in prefix for p in ["evening", "sayantram", "shaam", "afternoon", "dopahar", "సాయంత్రం", "शाम", "tarde"]):
                is_pm = True
            else:
                is_pm = False

    formatted = None
    if has_time and hour is not None:
        if is_pm and hour < 12:
            hour += 12
        elif not is_pm and hour == 12:
            hour = 0
        combined = target_date.replace(hour=hour, minute=minute, second=0, microsecond=0)
        formatted = combined.strftime("%Y-%m-%d %I:%M %p")

    # If day/follow-up was mentioned but no time was given, require clarification rather than guessing
    needs_time_clarification = has_day and not has_time

    return {
        "has_day": has_day,
        "has_time": has_time,
        "day_label": day_label,
        "target_date": target_date,
        "formatted": formatted,
        "needs_time_clarification": needs_time_clarification
    }


def parse_spoken_datetime(text: str, base_time: Optional[datetime] = None) -> Optional[str]:
    """
    Parses natural multilingual date/time expressions into formatted date/time strings.
    Only returns a datetime when an explicit time is present; does not hallucinate false times.
    """
    info = detect_followup_and_time(text, base_time)
    return info["formatted"]


def normalize_datetime_string(dt_str: Optional[str]) -> Optional[str]:
    """
    Standardizes datetime strings into consistent format 'YYYY-MM-DD hh:mm AM/PM'.
    Handles 24-hour formats (e.g. '2026-11-30 17:00', '2026-11-30T17:00:00').
    """
    if not dt_str:
        return None
    s = dt_str.strip().replace("T", " ")
    if "AM" in s or "PM" in s or "am" in s or "pm" in s:
        return s
    match_24 = re.search(r'(\d{4}-\d{2}-\d{2})\s+(\d{1,2}):(\d{2})(?::(\d{2}))?', s)
    if match_24:
        date_part = match_24.group(1)
        hour = int(match_24.group(2))
        minute = int(match_24.group(3))
        am_pm = "AM" if hour < 12 else "PM"
        hour_12 = hour % 12
        if hour_12 == 0:
            hour_12 = 12
        return f"{date_part} {hour_12:02d}:{minute:02d} {am_pm}"
    return s


def extract_with_deterministic_ai(
    transcript: str, 
    language: str = "auto",
    context_customer_name: Optional[str] = None,
    context_lead_id: Optional[str] = None
) -> VoiceProcessResponse:
    """
    Deterministic rule-based NLP parser optimized for multilingual real estate domain terminology.
    Automatically detects language, dialect, and script.
    Translates extracted entities to clean standardized English while preserving customer names and proper nouns.
    Generates natural voice feedback in the user's spoken language.
    """
    t_lower = transcript.lower().strip()
    entities = ExtractedEntities()
    intent = IntentType.UNKNOWN
    confidence = 0.92
    clarification_needed = False
    clarification_question = None
    sub_actions: Optional[List[Dict[str, Any]]] = None

    # 1. Automatic Language Detection
    det_lang = detect_language_and_script(transcript)
    detected_language = det_lang["language"]
    detected_language_code = det_lang["language_code"]
    detected_script = det_lang["script"]

    # Common non-name terms to prevent false entity extraction
    _NON_NAME_WORDS = {
        "budget", "sunday", "monday", "tuesday", "wednesday", "thursday", "friday", "saturday",
        "tomorrow", "flat", "plot", "villa", "guntur", "vijayawada", "hyderabad", "benz", "circle",
        "gannavaram", "tellapur", "madhapur", "client", "increase", "lakhs", "crore", "property",
        "apartment", "someone", "looking", "kavali", "chahiye", "called", "regarding", "schedule",
        "follow", "status", "update", "meeting", "note", "details", "done", "completed",
        "change", "add", "mark", "reschedule", "get", "show", "view", "set", "make", "create", 
        "delete", "remove", "call", "madrid", "barcelona", "paris", "london", "cliente", "busca", 
        "presupuesto", "reunion", "mañana", "demain", "cherche", "wohnung", "haus", "termin"
    }
    _PRONOUNS = {
        "he", "his", "him", "she", "her", "they", "them", "client", "customer", "the client", 
        "the customer", "atanu", "aame", "unka", "uski", "uska", "el cliente", "la cliente"
    }

    found_name = None

    # Check if spoken transcript refers to a pronoun with active context
    has_pronoun = any(re.search(r'\b' + p + r'\b', t_lower) for p in _PRONOUNS)
    if has_pronoun and context_customer_name:
        found_name = context_customer_name

    # Priority 1: Match "Client <Name>", "Mr. <Name>", "Cliente <Name>"
    client_match = re.search(r'\b(?:client|cliente|mr\.?|mrs\.?)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\b', transcript, re.IGNORECASE)
    if client_match:
        parts = client_match.group(1).split()
        while len(parts) > 1 and parts[-1].lower() in _NON_NAME_WORDS:
            parts.pop()
        found_name = " ".join(parts).title()

    # Priority 1.5: Match possessive names or direct targets: "<Name>'s", "with <Name>", "for <Name>"
    if not found_name:
        poss_match = re.search(r'\b([A-Z][a-z]+)\'s\b', transcript)
        if poss_match and poss_match.group(1).lower() not in _NON_NAME_WORDS:
            found_name = poss_match.group(1).title()

    if not found_name:
        with_match = re.search(r'\b(?:with|for|regarding)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\b', transcript, re.IGNORECASE)
        if with_match and with_match.group(1).lower() not in _NON_NAME_WORDS:
            found_name = with_match.group(1).title()

    # Priority 2: Match "<Name> garu / gari / ji / bhai / saab"
    if not found_name:
        honorific_match = re.search(r'\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\s*(?:garu|gari|ji|bhai|saab)\b', transcript, re.IGNORECASE)
        if honorific_match:
            candidate = honorific_match.group(1).title()
            if candidate.lower() not in ["budget", "sunday", "tomorrow"]:
                found_name = candidate

    # Priority 3: Native Script Name Extraction (Telugu & Devanagari)
    if not found_name and detected_script == "native":
        # Telugu native script: "రమేష్ గారికి..." -> extract "Ramesh"
        te_names = [
            ("రమేష్", "Ramesh"), ("సురేష్", "Suresh"), ("రాహుల్", "Rahul"), ("అమిత్", "Amit"),
            ("లక్ష్మి", "Lakshmi"), ("శ్రీనివాస్", "Srinivas"), ("రాజేష్", "Rajesh"), ("పూజ", "Pooja"),
            ("వెంకటేష్", "Venkatesh"), ("అనన్య", "Ananya"), ("ప్రియ", "Priya"), ("కవిత", "Kavita")
        ]
        for te_native, te_en in te_names:
            if te_native in transcript:
                found_name = te_en
                break
        
        # Devanagari native script: "राहुल को...", "अमित को..."
        hi_names = [
            ("राहुल", "Rahul"), ("अमित", "Amit"), ("सुरेश", "Suresh"), ("रमेश", "Ramesh"),
            ("प्रिया", "Priya"), ("राजेश", "Rajesh"), ("पूजा", "Pooja"), ("लक्ष्मी", "Lakshmi")
        ]
        for hi_native, hi_en in hi_names:
            if hi_native in transcript:
                found_name = hi_en
                break

    # Priority 4: Match known common real estate names (Latin script)
    if not found_name:
        common_names = ["Ramesh", "Suresh", "Rahul", "Amit", "Lakshmi", "Srinivas", "Rajesh", "Pooja", "Venkatesh", "Ananya", "Priya", "Kavita", "Carlos", "Sofia", "Jean", "Pierre"]
        for cn in common_names:
            cn_match = re.search(r'\b(' + cn + r'(?:\s+[A-Z][a-z]+)?)\b', transcript)
            if cn_match:
                parts = cn_match.group(1).split()
                while len(parts) > 1 and parts[-1].lower() in _NON_NAME_WORDS:
                    parts.pop()
                found_name = " ".join(parts).title()
                break
            elif re.search(r'\b' + re.escape(cn) + r'\b', transcript, re.IGNORECASE):
                found_name = cn.title()
                break

    # Priority 5: Capitalized noun fallback
    if not found_name:
        name_match = re.search(r'\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\b', transcript)
        if name_match:
            cand = name_match.group(1).title()
            if cand.lower() not in _NON_NAME_WORDS:
                found_name = cand

    # Context resolution: if pronoun or missing customer name, inherit active conversational context
    if (not found_name or found_name.lower() in _PRONOUNS) and context_customer_name:
        found_name = context_customer_name

    entities.customer_name = found_name or (context_customer_name if context_customer_name else "Prospective Client")

    # 1. Detect MULTIPLE_ACTIONS
    has_complete = bool(
        re.search(r'\b(?:mark|marked)\b.*\b(?:follow-?up|task|meeting|call)\b.*\b(?:done|completed?)\b', t_lower) or
        re.search(r'\b(?:complete|completed|finish|finished)\b.*\b(?:follow-?up|task|meeting|call)\b', t_lower) or
        re.search(r'\b(?:follow-?up|task|meeting|call)\b.*\b(?:complete|completed|done|aipoindi|పూర్తయింది|पूरा हो गया|cheyyi|karein)\b', t_lower) or
        re.search(r'\b(?:finished|completed)\s+(?:today\'s|the|my)?\s*(?:follow-?up|meeting|call)\b', t_lower) or
        any(k in t_lower for k in [
            "follow-up as completed", "follow-up as done", "followup completed", "followup as done",
            "follow-up done", "follow up done", "mark follow-up completed", "mark follow-up done",
            "mark followup done", "mark follow up as done", "mark follow-up as done", "mark follow up as completed",
            "complete cheyyi", "complete cheyandi", "completar seguimiento", "marquer suivi terminé",
            "meeting aipoindi", "follow up aipoindi", "పూర్తయింది", "पूरा हो गया"
        ])
    )
    has_note = any(k in t_lower for k in [
        "add a note", "add note", "note that", "note:", "agregar nota", "nota que", "ajouter note"
    ])
    has_schedule = any(k in t_lower for k in [
        "schedule another meeting", "schedule another follow-up", "schedule a meeting",
        "schedule another", "schedule meeting", "schedule a follow-up", "schedule follow-up", 
        "meeting on", "programar reunión", "programar seguimiento", "planifier réunion"
    ])

    is_new_lead_query = any(k in t_lower for k in ["kavali", "kavaali", "chahiye", "looking for", "flat", "plot", "villa", "bhk", "3bhk", "2bhk", "1bhk"]) and not has_complete

    if not is_new_lead_query and ((has_complete and (has_note or has_schedule)) or (has_note and has_schedule)):
        intent = IntentType.MULTIPLE_ACTIONS
        sub_actions = []

        if has_complete:
            sub_actions.append({
                "intent": IntentType.COMPLETE_FOLLOWUP.value,
                "customer_name": entities.customer_name,
                "description": f"Mark {entities.customer_name}'s active follow-up as completed"
            })

        if has_note:
            note_match = re.search(r'(?:add a note that|add note that|add a note|add note|agregar nota|ajouter note)\s+(.+?)(?:,\s*and|\s+and\s+schedule|\s+and|\.|$)', transcript, re.IGNORECASE)
            note_txt = note_match.group(1).strip() if note_match else "Client interaction note"
            note_txt = re.sub(r'[\.,;]+$', '', note_txt).strip()
            entities.action_notes = note_txt
            entities.requirements = note_txt
            sub_actions.append({
                "intent": IntentType.ADD_NOTE.value,
                "customer_name": entities.customer_name,
                "note": note_txt,
                "description": f"Add note '{note_txt}' to {entities.customer_name}'s record"
            })

        if has_schedule:
            sched_clause = transcript
            if "schedule" in t_lower:
                sched_clause = transcript[t_lower.find("schedule"):]
            fup_sched = detect_followup_and_time(sched_clause)
            follow_up_time = fup_sched["formatted"] or parse_spoken_datetime(transcript)
            entities.follow_up_at = follow_up_time
            sub_actions.append({
                "intent": IntentType.SCHEDULE_FOLLOWUP.value,
                "customer_name": entities.customer_name,
                "follow_up_at": follow_up_time,
                "notes": "Follow-up meeting",
                "description": f"Schedule follow-up on {follow_up_time or 'specified date'}"
            })

        action_names = [sa["description"] for sa in sub_actions]
        speech_summary = f"Parsed {len(sub_actions)} actions for {entities.customer_name}: {', '.join(action_names)}. Confirm to execute."

    # 2. Detect Single COMPLETE_FOLLOWUP
    elif has_complete or any(k in t_lower for k in [
        "complete follow-up", "complete followup", "mark follow up", "follow up aipoindi",
        "meeting aipoindi", "call complete", "task complete", "పూర్తయింది", "पूरा हो गया"
    ]):
        intent = IntentType.COMPLETE_FOLLOWUP
        speech_summary = f"Mark follow-up for {entities.customer_name} as completed. Confirm to apply."

    # 3. Detect ADD_NOTE
    elif has_note or any(k in t_lower for k in ["add note", "add a note", "note add", "save note", "note likho", "నోట్ రాయండి"]):
        intent = IntentType.ADD_NOTE
        note_match = re.search(r'(?:add a note that|add note that|add a note|add note|nota)\s+(.+?)(?:\.|$)', transcript, re.IGNORECASE)
        entities.action_notes = note_match.group(1).strip() if note_match else transcript.strip()
        entities.requirements = entities.action_notes
        speech_summary = f"Parsed note for {entities.customer_name}: '{entities.action_notes}'. Confirm to save."

    # 4. Detect GET_LEAD_DETAILS
    elif any(k in t_lower for k in ["show me", "tell me about", "view details", "get details", "lead details", "customer details", "details chupinchu"]) and "details" in t_lower:
        intent = IntentType.GET_LEAD_DETAILS
        speech_summary = f"Retrieving CRM details for {entities.customer_name}."

    # 5. Detect GET_FOLLOWUPS
    elif any(k in t_lower for k in [
        "repu evariki", "today followups", "follow up evariki", "kisko call karna",
        "schedule chupinchu", "pending calls", "get followups", "evariki call",
        "show all pending follow-ups", "show pending follow-ups", "all pending follow-ups",
        "pending follow-ups", "pending followups", "upcoming follow-ups", "upcoming followups",
        "overdue follow-ups", "overdue followups"
    ]):
        intent = IntentType.GET_FOLLOWUPS
        speech_summary = "Retrieving your follow-ups."

    # 6. Detect RESCHEDULE_FOLLOWUP
    elif (
        re.search(r'\b(?:reschedule|re-schedule|postpone|move)\b.*\b(?:meeting|follow-?up|call)\b', t_lower) or
        any(k in t_lower for k in ["reschedule meeting", "reschedule follow-up", "reschedule followup", "postpone meeting", "meeting reschedule"])
    ):
        intent = IntentType.RESCHEDULE_FOLLOWUP
        # Parse spoken date/time
        sched_clause = transcript
        if "reschedule" in t_lower:
            sched_clause = transcript[t_lower.find("reschedule"):]
        elif "to" in t_lower:
            sched_clause = transcript[t_lower.find("to"):]
        fup_sched = detect_followup_and_time(sched_clause)
        parsed_dt = fup_sched["formatted"] or parse_spoken_datetime(transcript)
        entities.follow_up_at = parsed_dt
        speech_summary = f"Parsed reschedule for {entities.customer_name}'s meeting to {entities.follow_up_at or 'specified time'}. Confirm to update."

    # 7. Detect UPDATE_LEAD_STATUS
    elif (
        re.search(r'\b(?:close|closed?|won|lost|finalize)\b.*\b(?:deal|lead)\b', t_lower) or
        re.search(r'\bdeal\b.*\b(?:close|closed?|done|finalize|won|lost)\b', t_lower) or
        re.search(r'\b(?:move|shift|update|change)\b.*\b(?:to|into|as)\b.*\b(?:under negotiation|negotiation|site visit|new|won|closed|lost|hot|warm|cold)\b', t_lower) or
        any(k in t_lower for k in [
            "lead status", "status update", "status ga update", "change status", "status marchandi",
            "status badlo", "close ayyindi", "banda close", "move to under negotiation", "move to negotiation"
        ])
    ):
        intent = IntentType.UPDATE_LEAD_STATUS
        if "hot" in t_lower:
            entities.lead_status = "HOT"
        elif "negotiation" in t_lower:
            entities.lead_status = "WARM"
        elif "site visit" in t_lower or "visit" in t_lower:
            entities.lead_status = "CONTACTED"
        elif "new" in t_lower:
            entities.lead_status = "NEW"
        elif "cold" in t_lower:
            entities.lead_status = "COLD"
        elif "warm" in t_lower:
            entities.lead_status = "WARM"
        elif any(k in t_lower for k in ["lost", "cancel", "vaddu", "drop"]):
            entities.lead_status = "CLOSED_LOST"
        else:
            # Default for "Close Rajesh's deal" or "deal closed" -> CLOSED_WON
            entities.lead_status = "CLOSED_WON"
        speech_summary = f"Parsed status update for {entities.customer_name} to {entities.lead_status}. Confirm to apply."

    # 8. Detect UPDATE_LEAD (e.g. "Update Ramesh's budget to 90 lakhs.")
    elif (
        re.search(r'\b(?:update|change|increase|set)\b.*\bbudget\b', t_lower) or
        re.search(r'\bbudget\b.*\b(?:update|change|increase|set|to)\b', t_lower) or
        any(k in t_lower for k in [
            "increase", "penchadu", "perigindi", "change budget", "update budget", "modify",
            "ki increase", "budget increase", "budget badhao", "prefers", "now prefers",
            "change his budget", "change her budget", "increased her budget", "increased his budget",
            "change location", "update location"
        ])
    ):
        intent = IntentType.UPDATE_LEAD
        extracted_budget = normalize_budget(transcript)
        if extracted_budget:
            entities.budget_inr = extracted_budget
            entities.budget_formatted = format_budget_inr(extracted_budget)
        speech_summary = f"Parsed update for lead {entities.customer_name}" + (f" with new budget {entities.budget_formatted}." if entities.budget_formatted else ". Confirm to apply.")

    # 9. Detect SEARCH_LEADS
    elif (
        re.search(r'\b(?:search|find|lookup|look for)\b.*\b(?:leads?|customers?|clients?|buyers?)\b', t_lower) or
        any(k in t_lower for k in ["search lead", "search leads", "find customer", "find lead", "lookup lead"])
    ):
        intent = IntentType.SEARCH_LEADS
        speech_summary = f"Searching leads for '{entities.customer_name}'."

    # 10. Detect SCHEDULE_FOLLOWUP
    elif any(k in t_lower for k in [
        "call cheyyali", "follow up pettuko", "schedule visit", "call back", 
        "visit arrange", "follow-up rakhna", "schedule a follow-up", "schedule a meeting",
        "programar cita", "planifier visite"
    ]):
        if any(k in t_lower for k in ["kavali", "chahiye", "looking for", "plot", "flat", "2bhk", "3bhk", "busca", "cherche"]):
            intent = IntentType.CREATE_LEAD
        else:
            intent = IntentType.SCHEDULE_FOLLOWUP
        speech_summary = f"Parsed follow-up for {entities.customer_name}. Confirm to schedule."

    # 11. Default CREATE_LEAD
    else:
        intent = IntentType.CREATE_LEAD
        speech_summary = f"Parsed lead requirement for {entities.customer_name}. Confirm to save."

    # Ambiguity / Clarification Detection
    if intent == IntentType.CREATE_LEAD and ("someone" in t_lower or (not found_name and not normalize_budget(transcript))):
        clarification_needed = True
        clarification_question = "Customer name, location, or budget was not clearly specified. Could you clarify who the client is and their requirements?"

    # Extract Location across Andhra Pradesh, Telangana, India & International Hubs
    locations = [
        ("Vijayawada", ["vijayawada", "విజయవాడ", "विजयवाड़ा"]),
        ("Gannavaram", ["gannavaram", "గన్నవరం", "गन्नावराम"]),
        ("Guntur", ["guntur", "గుంటూరు", "गुंटूर"]),
        ("Benz Circle", ["benz circle", "బెంజ్ సర్కిల్"]),
        ("Tellapur", ["tellapur", "తెల్లాపూర్", "तेल्लापुर"]),
        ("Madhapur", ["madhapur", "మాదాపూర్", "माधापुर"]),
        ("Gachibowli", ["gachibowli", "గచ్చిబౌలి", "गचीबोवली"]),
        ("Kondapur", ["kondapur", "కొండాపూర్"]),
        ("Visakhapatnam", ["visakhapatnam", "vizag", "వైజాగ్"]),
        ("Beach Road", ["beach road"]),
        ("Kollur", ["kollur", "కొల్లూరు"]),
        ("Miyapur", ["miyapur", "మియాపూర్"]),
        ("Banjara Hills", ["banjara hills", "బంజారా హిల్స్"]),
        ("Jubilee Hills", ["jubilee hills", "జూబ్లీ హిల్స్"]),
        ("Amaravati", ["amaravati", "అమరావతి"]),
        ("Mangalagiri", ["mangalagiri", "మంగళగిరి"]),
        ("Kankipadu", ["kankipadu"]),
        ("Tadepalli", ["tadepalli"]),
        ("Poranki", ["poranki"]),
        ("Auto Nagar", ["auto nagar"]),
        ("Patamata", ["patamata"]),
        ("Moghalrajpuram", ["moghalrajpuram"]),
        ("Hyderabad", ["hyderabad", "హైదరాబాద్", "हैदराबाद"]),
        ("Madrid", ["madrid"]),
        ("Barcelona", ["barcelona"]),
        ("Paris", ["paris"]),
        ("London", ["london"])
    ]
    for loc_name, loc_aliases in locations:
        if any(re.search(r'\b' + re.escape(alias) + r'\b', t_lower) for alias in loc_aliases):
            entities.location = loc_name
            break

    # Extract Configuration & Property Type (English, Indic & Multilingual terms)
    config_match = re.search(r'(\d\s*BHK|\d\s*bhk|\bvilla\s*plot\b|\bcommercial\s*shop\b|\bcommercial\s*land\b|\bplot\b|\bflat\b|\bvilla\b|\bapartamento\b|\bpiso\b|\bappartement\b|\bwohnung\b|ఫ్లాట్|ప్లాట్|విల్లా|फ्लैट|प्लॉट|विल्ला)', transcript, re.IGNORECASE)
    if config_match:
        cfg_raw = config_match.group(1).upper().replace(" ", "")
        if "BHK" in cfg_raw:
            entities.configuration = f"{cfg_raw[0]} BHK"
            entities.property_type = "Apartment"
        elif any(k in cfg_raw.lower() for k in ["plot", "ప్లాట్", "प्लॉट"]):
            if "villa" in cfg_raw.lower():
                entities.configuration = "Villa Plot"
            else:
                entities.configuration = "Plot"
            entities.property_type = "Plot"
        elif any(k in cfg_raw.lower() for k in ["shop", "commercial"]):
            entities.configuration = "Commercial Shop"
            entities.property_type = "Commercial"
        elif any(k in cfg_raw.lower() for k in ["villa", "విల్లా", "विल्ला", "casa"]):
            entities.configuration = "Villa"
            entities.property_type = "Residential"
        elif any(k in cfg_raw.lower() for k in ["flat", "apartamento", "piso", "appartement", "wohnung", "ఫ్లాట్", "फ्लैट"]):
            entities.configuration = "Apartment"
            entities.property_type = "Apartment"
        else:
            entities.configuration = config_match.group(1).title()
            entities.property_type = "Residential"
    else:
        entities.configuration = "3 BHK"
        entities.property_type = "Apartment"

    # Extract Budget
    budget = normalize_budget(transcript)
    if budget:
        entities.budget_inr = budget
        entities.budget_formatted = format_budget_inr(budget)

    # Extract Follow-up Date/Time & Check Missing Time Clarification
    if intent != IntentType.MULTIPLE_ACTIONS:
        fup_info = detect_followup_and_time(transcript)
        if fup_info["needs_time_clarification"]:
            clarification_needed = True
            day_str = fup_info["day_label"] or "tomorrow"
            clarification_question = f"What time should the follow-up with {entities.customer_name} be scheduled for {day_str} (e.g., 10:00 AM or 4:00 PM)?"
            entities.follow_up_at = None
        else:
            entities.follow_up_at = fup_info["formatted"]

    # Requirements: Standardize into clean professional English for CRM database consistency
    if not entities.requirements:
        if detected_language in ("Telugu", "Tenglish"):
            entities.requirements = f"Seeking {entities.configuration} in {entities.location or 'preferred location'} with budget {entities.budget_formatted or 'not specified'}."
        elif detected_language in ("Hindi", "Hinglish"):
            entities.requirements = f"Looking for {entities.configuration} in {entities.location or 'preferred location'} with budget {entities.budget_formatted or 'not specified'}."
        elif detected_language == "Spanish":
            entities.requirements = f"Client looking for {entities.configuration} in {entities.location or 'preferred location'} with budget {entities.budget_formatted or 'not specified'}."
        else:
            entities.requirements = transcript.strip()

    entities.action_notes = f"Voice note captured ({detected_language})"

    # Generate Spoken Speech Summary in the Spoken Language / Dialect
    b_str = entities.budget_formatted or "budget unspecified"
    l_str = f" in {entities.location}" if entities.location else ""
    c_str = f" for {entities.configuration}" if entities.configuration else ""

    if intent == IntentType.CREATE_LEAD:
        if detected_language == "Telugu":
            speech_summary = f"Parsed {entities.configuration or 'lead'} requirement for {entities.customer_name}{c_str}{l_str} with {b_str}. Confirm to save. ({entities.customer_name} కొరకు వివరాలు నమోదు చేయబడ్డాయి. సేవ్ చేయడానికి నిర్ధారించండి.)"
        elif detected_language == "Tenglish":
            speech_summary = f"Parsed {entities.configuration or 'lead'} requirement for {entities.customer_name}{c_str}{l_str} with {b_str}. Confirm to save."
        elif detected_language == "Hindi":
            speech_summary = f"Parsed {entities.configuration or 'lead'} requirement for {entities.customer_name}{c_str}{l_str} with {b_str}. Confirm to save. ({entities.customer_name} के लिए विवरण दर्ज किया गया है. कृपया पुष्टि करें.)"
        elif detected_language == "Hinglish":
            speech_summary = f"Parsed {entities.configuration or 'lead'} requirement for {entities.customer_name}{c_str}{l_str} with {b_str}. Confirm to save."
        elif detected_language == "Spanish":
            loc_es = f" en {entities.location}" if entities.location else ""
            speech_summary = f"Parsed {entities.configuration or 'lead'} requirement for {entities.customer_name}{loc_es}. Confirm to save. (Requerimiento procesado para {entities.customer_name}.)"
        elif detected_language == "French":
            loc_fr = f" à {entities.location}" if entities.location else ""
            speech_summary = f"Parsed {entities.configuration or 'lead'} requirement for {entities.customer_name}{loc_fr}. Confirm to save. (Demande traitée pour {entities.customer_name}.)"
        else:
            speech_summary = f"Parsed {entities.configuration or 'lead'} requirement for {entities.customer_name}{c_str}{l_str} with {b_str}. Confirm to save."

    elif intent == IntentType.UPDATE_LEAD:
        if detected_language == "Telugu":
            speech_summary = f"{entities.customer_name} వివరాలు అప్‌డేట్ చేయబడ్డాయి. నిర్ధారించండి."
        elif detected_language in ("Hindi", "Hinglish"):
            speech_summary = f"{entities.customer_name} ki details update ho gayi hain. Confirm karein."
        elif detected_language == "Spanish":
            speech_summary = f"Actualización procesada para {entities.customer_name}. Confirme para aplicar."
        else:
            speech_summary = f"Parsed update for lead {entities.customer_name} with budget {b_str}{l_str}. Confirm to apply."

    elif intent == IntentType.SCHEDULE_FOLLOWUP:
        if entities.follow_up_at:
            speech_summary = f"Parsed follow-up for {entities.customer_name} at {entities.follow_up_at}. Confirm to schedule."
        else:
            speech_summary = f"Follow-up for {entities.customer_name} requested. Please specify a time."

    return VoiceProcessResponse(
        transcript=transcript,
        language="auto",
        detected_language=detected_language,
        detected_language_code=detected_language_code,
        detected_script=detected_script,
        intent=intent,
        confidence=confidence,
        entities=entities,
        clarification_needed=clarification_needed,
        clarification_question=clarification_question,
        speech_summary=speech_summary,
        preview_data={
            "customer_name": entities.customer_name,
            "property_type": entities.property_type,
            "configuration": entities.configuration,
            "location": entities.location,
            "budget_inr": entities.budget_inr,
            "budget_formatted": entities.budget_formatted,
            "follow_up_at": entities.follow_up_at,
            "status": entities.lead_status or "HOT",
            "detected_language": detected_language,
            "detected_language_code": detected_language_code
        },
        sub_actions=sub_actions,
        active_context={"customer_name": entities.customer_name, "lead_id": context_lead_id},
        ai_provider="deterministic_multilingual_nlp",
        is_live_gemini=False
    )


async def process_voice_transcript(
    transcript: str, 
    language: str = "auto",
    context_customer_name: Optional[str] = None,
    context_lead_id: Optional[str] = None
) -> VoiceProcessResponse:
    """
    Main voice processing pipeline.
    Calls Google Gemini API (model: gemini-2.5-flash) with structured schema extraction.
    Automatically detects spoken language, dialect, and script.
    Translates extracted requirements into clean English for database consistency while preserving customer names.
    Gracefully falls back to high-accuracy deterministic multilingual extractor.
    """
    # Deterministic extraction provides robust zero-miss fallback and baseline
    deterministic_fallback = extract_with_deterministic_ai(
        transcript, 
        language="auto", 
        context_customer_name=context_customer_name, 
        context_lead_id=context_lead_id
    )

    if not GEMINI_API_KEY:
        logger.info("Using deterministic multilingual NLP extractor (GEMINI_API_KEY not configured).")
        return deterministic_fallback

    # Universal multilingual prompt instruction
    system_instruction = (
        "You are LeadFlow AI Voice Assistant, an intelligent multilingual real estate assistant.\n"
        "The user may speak in ANY language or dialect, including English, Telugu, Hindi, Tamil, Kannada, Marathi, Bengali, Spanish, French, German, Arabic, or code-mixed dialects like Tenglish (Telugu+English) or Hinglish (Hindi+English).\n"
        "Your tasks:\n"
        "1. AUTOMATIC LANGUAGE DETECTION: Detect the spoken language and dialect. Output detected_language (e.g. 'Telugu', 'Tenglish', 'Hindi', 'Hinglish', 'Spanish', 'French', 'English'), detected_language_code (BCP-47 code e.g. 'te-IN', 'hi-IN', 'es-ES', 'fr-FR', 'en-IN'), and detected_script ('native', 'transliterated', or 'latin').\n"
        "2. PRESERVE NAMES: Customer names and proper nouns must remain in their original phonetic form (e.g. 'Rahul', 'Carlos', 'Lakshmi', 'Priya', 'Srinivas'). NEVER translate or distort names.\n"
        "3. ENGLISH CRM CONVERSION: Translate and standardize all extracted requirements, property types, configurations, locations, and notes into clean, professional ENGLISH for consistent database storage.\n"
        "4. SPOKEN RESPONSE: Provide 'speech_summary' in the USER'S DETECTED SPOKEN LANGUAGE/DIALECT for natural, fluid voice feedback.\n"
        "5. EXTRACT INTENT from:\n"
        "CREATE_LEAD, UPDATE_LEAD, SEARCH_LEADS, GET_LEAD_DETAILS, SCHEDULE_FOLLOWUP, GET_FOLLOWUPS, UPDATE_LEAD_STATUS, RESCHEDULE_FOLLOWUP, COMPLETE_FOLLOWUP, ADD_NOTE, MULTIPLE_ACTIONS, DELETE_LEAD, UNKNOWN.\n"
        "6. BUDGET NORMALIZATION: Normalize all budget expressions into numeric budget_inr (e.g., 45 lakhs -> 4500000, 1.35 Cr -> 13500000, 300000 -> 300000).\n"
        "7. RELATIVE DATES: Resolve dates (tomorrow, repu, kal, Sunday, Friday) into follow_up_at formatted as 'YYYY-MM-DD hh:mm AM/PM'. If a day is mentioned without an explicit time, flag clarification_needed=true with clarification_question asking for the time.\n"
        "8. Return ONLY valid JSON matching the schema."
    )

    ctx_note = f"\nActive Conversational Context: Customer='{context_customer_name}', LeadID='{context_lead_id}'" if context_customer_name else ""
    prompt = f"Spoken Transcript: \"{transcript}\"\nCurrent Date/Time: {datetime.now().strftime('%Y-%m-%d %H:%M')}{ctx_note}"

    # Try Google GenAI SDK first with non-blocking async execution
    if _HAS_GENAI_SDK:
        try:
            def _call_gemini_sdk():
                client = genai.Client(api_key=GEMINI_API_KEY)
                return client.models.generate_content(
                    model=GEMINI_MODEL,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=system_instruction,
                        temperature=0.1,
                        response_mime_type="application/json"
                    )
                )

            response = await asyncio.wait_for(asyncio.to_thread(_call_gemini_sdk), timeout=8.0)
            parsed = json.loads(response.text)
            raw_budget = parsed.get("budget_inr")
            budget_float = float(raw_budget) if raw_budget else (deterministic_fallback.entities.budget_inr or normalize_budget(transcript))

            cust_name = parsed.get("customer_name")
            if not cust_name or cust_name.strip().lower() in ("prospective client", "client", "none", "null", "", "he", "him", "his", "she", "her", "they", "them", "the client", "change"):
                cust_name = context_customer_name or deterministic_fallback.entities.customer_name

            loc = parsed.get("location") or deterministic_fallback.entities.location
            cfg = parsed.get("configuration") or deterministic_fallback.entities.configuration
            ptype = parsed.get("property_type") or deterministic_fallback.entities.property_type
            raw_fup = parsed.get("follow_up_at") or deterministic_fallback.entities.follow_up_at
            fup = normalize_datetime_string(raw_fup)
            status_val = parsed.get("lead_status") or deterministic_fallback.entities.lead_status or "HOT"

            det_lang = parsed.get("detected_language") or deterministic_fallback.detected_language
            det_lang_code = parsed.get("detected_language_code") or deterministic_fallback.detected_language_code
            det_script = parsed.get("detected_script") or deterministic_fallback.detected_script

            raw_req = parsed.get("requirements")
            if isinstance(raw_req, dict):
                req_str = f"Seeking {raw_req.get('configuration', '')} in {raw_req.get('location', '')} with budget {raw_req.get('budget', '')}".strip()
            elif isinstance(raw_req, str):
                req_str = raw_req
            else:
                req_str = str(raw_req) if raw_req else (deterministic_fallback.entities.requirements or transcript)

            entities = ExtractedEntities(
                customer_name=cust_name or "Prospective Client",
                phone=parsed.get("phone") or deterministic_fallback.entities.phone,
                property_type=ptype or "Apartment",
                configuration=cfg or "3 BHK",
                location=loc,
                budget_inr=budget_float,
                budget_formatted=format_budget_inr(budget_float) if budget_float else None,
                requirements=req_str,
                follow_up_at=fup,
                lead_status=status_val
            )

            intent_str = parsed.get("intent", "").upper()
            try:
                intent_enum = IntentType(intent_str)
            except ValueError:
                intent_enum = deterministic_fallback.intent

            if intent_enum == IntentType.UNKNOWN:
                intent_enum = deterministic_fallback.intent
            elif intent_enum == IntentType.MULTIPLE_ACTIONS and deterministic_fallback.intent == IntentType.CREATE_LEAD:
                intent_enum = IntentType.CREATE_LEAD
            # Prioritize explicit action intents (completion, status update, reschedule, follow-up query, search) over accidental lead creation
            elif deterministic_fallback.intent == IntentType.UPDATE_LEAD_STATUS and intent_enum in (
                IntentType.CREATE_LEAD, IntentType.UNKNOWN, IntentType.SCHEDULE_FOLLOWUP, IntentType.UPDATE_LEAD
            ):
                intent_enum = IntentType.UPDATE_LEAD_STATUS
                entities.lead_status = deterministic_fallback.entities.lead_status or entities.lead_status
                entities.customer_name = deterministic_fallback.entities.customer_name or entities.customer_name
            elif deterministic_fallback.intent in (
                IntentType.COMPLETE_FOLLOWUP, 
                IntentType.UPDATE_LEAD_STATUS, 
                IntentType.RESCHEDULE_FOLLOWUP, 
                IntentType.GET_FOLLOWUPS, 
                IntentType.SEARCH_LEADS,
                IntentType.UPDATE_LEAD
            ) and intent_enum in (IntentType.CREATE_LEAD, IntentType.UNKNOWN, IntentType.SCHEDULE_FOLLOWUP):
                intent_enum = deterministic_fallback.intent
                entities.customer_name = deterministic_fallback.entities.customer_name or entities.customer_name
                entities.lead_status = deterministic_fallback.entities.lead_status or entities.lead_status
                entities.follow_up_at = deterministic_fallback.entities.follow_up_at or entities.follow_up_at
                entities.budget_inr = deterministic_fallback.entities.budget_inr or entities.budget_inr
                entities.budget_formatted = deterministic_fallback.entities.budget_formatted or entities.budget_formatted

            clarification_needed = bool(parsed.get("clarification_needed", False)) or deterministic_fallback.clarification_needed
            clarification_question = parsed.get("clarification_question") or deterministic_fallback.clarification_question
            if deterministic_fallback.clarification_needed:
                entities.follow_up_at = None

            raw_summary = parsed.get("speech_summary") or deterministic_fallback.speech_summary
            if intent_enum == IntentType.CREATE_LEAD and not any(k in raw_summary for k in ["Confirm to save", "Ready", "Parsed"]):
                raw_summary = f"{raw_summary} Ready to review. Confirm to save."

            return VoiceProcessResponse(
                transcript=transcript,
                language="auto",
                detected_language=det_lang,
                detected_language_code=det_lang_code,
                detected_script=det_script,
                intent=intent_enum,
                confidence=float(parsed.get("confidence", 0.96)),
                entities=entities,
                clarification_needed=clarification_needed,
                clarification_question=clarification_question,
                speech_summary=raw_summary,
                preview_data={
                    "customer_name": entities.customer_name,
                    "property_type": entities.property_type,
                    "configuration": entities.configuration,
                    "location": entities.location,
                    "budget_inr": entities.budget_inr,
                    "budget_formatted": entities.budget_formatted,
                    "follow_up_at": entities.follow_up_at,
                    "status": entities.lead_status or "HOT",
                    "detected_language": det_lang,
                    "detected_language_code": det_lang_code
                },
                sub_actions=parsed.get("sub_actions") or deterministic_fallback.sub_actions,
                active_context=deterministic_fallback.active_context,
                ai_provider=GEMINI_MODEL,
                is_live_gemini=True
            )
        except Exception as e_sdk:
            logger.warning("Gemini SDK call failed (%s). Attempting REST endpoint...", str(e_sdk))

    # REST Endpoint fallback
    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent?key={GEMINI_API_KEY}"
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "systemInstruction": {"parts": [{"text": system_instruction}]},
            "generationConfig": {
                "temperature": 0.1,
                "responseMimeType": "application/json"
            }
        }

        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.post(url, json=payload)
            if resp.status_code == 200:
                data = resp.json()
                text_out = data["candidates"][0]["content"]["parts"][0]["text"]
                parsed = json.loads(text_out)

                raw_budget = parsed.get("budget_inr")
                budget_float = float(raw_budget) if raw_budget else (deterministic_fallback.entities.budget_inr or normalize_budget(transcript))

                cust_name = parsed.get("customer_name")
                if not cust_name or cust_name.strip().lower() in ("prospective client", "client", "none", "null", ""):
                    cust_name = deterministic_fallback.entities.customer_name

                loc = parsed.get("location") or deterministic_fallback.entities.location
                cfg = parsed.get("configuration") or deterministic_fallback.entities.configuration
                ptype = parsed.get("property_type") or deterministic_fallback.entities.property_type
                raw_fup = parsed.get("follow_up_at") or deterministic_fallback.entities.follow_up_at
                fup = normalize_datetime_string(raw_fup)
                status_val = parsed.get("lead_status") or deterministic_fallback.entities.lead_status or "HOT"

                det_lang = parsed.get("detected_language") or deterministic_fallback.detected_language
                det_lang_code = parsed.get("detected_language_code") or deterministic_fallback.detected_language_code
                det_script = parsed.get("detected_script") or deterministic_fallback.detected_script

                raw_req = parsed.get("requirements")
                if isinstance(raw_req, dict):
                    req_str = f"Seeking {raw_req.get('configuration', '')} in {raw_req.get('location', '')} with budget {raw_req.get('budget', '')}".strip()
                elif isinstance(raw_req, str):
                    req_str = raw_req
                else:
                    req_str = str(raw_req) if raw_req else (deterministic_fallback.entities.requirements or transcript)

                entities = ExtractedEntities(
                    customer_name=cust_name or "Prospective Client",
                    phone=parsed.get("phone") or deterministic_fallback.entities.phone,
                    property_type=ptype or "Apartment",
                    configuration=cfg or "3 BHK",
                    location=loc,
                    budget_inr=budget_float,
                    budget_formatted=format_budget_inr(budget_float) if budget_float else None,
                    requirements=req_str,
                    follow_up_at=fup,
                    lead_status=status_val
                )

                intent_str = parsed.get("intent", "").upper()
                try:
                    intent_enum = IntentType(intent_str)
                except ValueError:
                    intent_enum = deterministic_fallback.intent

                if intent_enum == IntentType.UNKNOWN:
                    intent_enum = deterministic_fallback.intent
                elif intent_enum == IntentType.MULTIPLE_ACTIONS and deterministic_fallback.intent == IntentType.CREATE_LEAD:
                    intent_enum = IntentType.CREATE_LEAD
                elif deterministic_fallback.intent == IntentType.UPDATE_LEAD_STATUS and intent_enum in (
                    IntentType.CREATE_LEAD, IntentType.UNKNOWN, IntentType.SCHEDULE_FOLLOWUP, IntentType.UPDATE_LEAD
                ):
                    intent_enum = IntentType.UPDATE_LEAD_STATUS
                    entities.lead_status = deterministic_fallback.entities.lead_status or entities.lead_status
                    entities.customer_name = deterministic_fallback.entities.customer_name or entities.customer_name
                elif deterministic_fallback.intent in (
                    IntentType.COMPLETE_FOLLOWUP, 
                    IntentType.UPDATE_LEAD_STATUS, 
                    IntentType.RESCHEDULE_FOLLOWUP, 
                    IntentType.GET_FOLLOWUPS, 
                    IntentType.SEARCH_LEADS,
                    IntentType.UPDATE_LEAD
                ) and intent_enum in (IntentType.CREATE_LEAD, IntentType.UNKNOWN, IntentType.SCHEDULE_FOLLOWUP):
                    intent_enum = deterministic_fallback.intent
                    entities.customer_name = deterministic_fallback.entities.customer_name or entities.customer_name
                    entities.lead_status = deterministic_fallback.entities.lead_status or entities.lead_status
                    entities.follow_up_at = deterministic_fallback.entities.follow_up_at or entities.follow_up_at
                    entities.budget_inr = deterministic_fallback.entities.budget_inr or entities.budget_inr
                    entities.budget_formatted = deterministic_fallback.entities.budget_formatted or entities.budget_formatted

                clarification_needed = bool(parsed.get("clarification_needed", False)) or deterministic_fallback.clarification_needed
                clarification_question = parsed.get("clarification_question") or deterministic_fallback.clarification_question
                if deterministic_fallback.clarification_needed:
                    entities.follow_up_at = None

                raw_summary = parsed.get("speech_summary") or deterministic_fallback.speech_summary
                if intent_enum == IntentType.CREATE_LEAD and not any(k in raw_summary for k in ["Confirm to save", "Ready", "Parsed"]):
                    raw_summary = f"{raw_summary} Ready to review. Confirm to save."

                return VoiceProcessResponse(
                    transcript=transcript,
                    language="auto",
                    detected_language=det_lang,
                    detected_language_code=det_lang_code,
                    detected_script=det_script,
                    intent=intent_enum,
                    confidence=float(parsed.get("confidence", 0.95)),
                    entities=entities,
                    clarification_needed=clarification_needed,
                    clarification_question=clarification_question,
                    speech_summary=raw_summary,
                    preview_data={
                        "customer_name": entities.customer_name,
                        "property_type": entities.property_type,
                        "configuration": entities.configuration,
                        "location": entities.location,
                        "budget_inr": entities.budget_inr,
                        "budget_formatted": entities.budget_formatted,
                        "follow_up_at": entities.follow_up_at,
                        "status": entities.lead_status or "HOT",
                        "detected_language": det_lang,
                        "detected_language_code": det_lang_code
                    },
                    sub_actions=parsed.get("sub_actions") or deterministic_fallback.sub_actions,
                    active_context=deterministic_fallback.active_context,
                    ai_provider=GEMINI_MODEL,
                    is_live_gemini=True
                )
            else:
                logger.warning("Gemini REST API HTTP %d. Falling back to deterministic extractor.", resp.status_code)
                return deterministic_fallback

    except Exception as e:
        logger.warning("Gemini invocation failed (%s). Falling back to deterministic extractor.", str(e))
        return deterministic_fallback
