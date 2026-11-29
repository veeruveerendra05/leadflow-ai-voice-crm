import re
import uuid
import logging
from datetime import datetime, timezone, timedelta
from typing import List, Optional, Dict, Any
from fastapi import HTTPException, status

from database import get_notes_collection, _in_memory_notes, is_mongo_connected
from schemas.schemas import NoteCreate, NoteUpdate, NoteResponse
from services.gemini_service import detect_language_and_script, GEMINI_API_KEY, GEMINI_MODEL, _HAS_GENAI_SDK
import services.lead_service as lead_service

if _HAS_GENAI_SDK:
    from google import genai
    from google.genai import types

logger = logging.getLogger("note_service")
IST = timezone(timedelta(hours=5, minutes=30))


def _now_iso() -> str:
    return datetime.now(IST).isoformat()


def _generate_note_id(user_id: str) -> str:
    col = get_notes_collection()
    if col is not None and is_mongo_connected():
        try:
            total_count = col.count_documents({}) + 1
            candidate = f"NOTE-{100 + total_count}"
            if not col.find_one({"note_id": candidate}):
                return candidate
        except Exception:
            pass
    user_notes = [n for n in _in_memory_notes.values()]
    count = len(user_notes) + 1
    candidate = f"NOTE-{100 + count}"
    if candidate not in _in_memory_notes:
        return candidate
    return f"NOTE-{uuid.uuid4().hex[:6].upper()}"


def create_note(note_in: NoteCreate, user_id: str) -> NoteResponse:
    now = _now_iso()
    note_id = _generate_note_id(user_id)

    # If lead_id was not provided but customer_name was, try to match lead
    lead_id = note_in.lead_id
    customer_name = note_in.customer_name
    if not lead_id and customer_name:
        matching_lead = lead_service.find_lead_by_name(customer_name, user_id=user_id)
        if matching_lead:
            lead_id = matching_lead.lead_id
            customer_name = matching_lead.customer_name

    doc: Dict[str, Any] = {
        "note_id": note_id,
        "user_id": user_id,
        "lead_id": lead_id,
        "customer_name": customer_name,
        "title": note_in.title.strip(),
        "original_transcript": note_in.original_transcript or "",
        "processed_content": note_in.processed_content.strip(),
        "detected_language": note_in.detected_language or "English",
        "created_at": now,
        "updated_at": now,
    }

    is_persistent = False
    storage_mode = "temporary_demo_storage"

    col = get_notes_collection()
    if col is not None and is_mongo_connected():
        try:
            col.insert_one(dict(doc))
            is_persistent = True
            storage_mode = "persistent_mongodb"
        except Exception as e:
            logger.error("Database persistence write failed for note %s: %s", note_id, str(e))
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=f"Database write failed. Unable to persist note to MongoDB: {str(e)}"
            )

    doc["storage_mode"] = storage_mode
    doc["is_persistent"] = is_persistent

    _in_memory_notes[note_id] = doc
    return NoteResponse(**doc)


def get_all_notes(
    user_id: str,
    search: Optional[str] = None,
    lead_id: Optional[str] = None,
    limit: int = 100
) -> List[NoteResponse]:
    """Retrieves all notes strictly scoped to the authenticated user."""
    col = get_notes_collection()
    notes_list: List[Dict[str, Any]] = []

    query: Dict[str, Any] = {"user_id": user_id}
    if lead_id:
        query["lead_id"] = lead_id

    if col is not None and is_mongo_connected():
        try:
            cursor = col.find(query).sort("created_at", -1).limit(limit)
            for d in cursor:
                d.pop("_id", None)
                d["storage_mode"] = "persistent_mongodb"
                d["is_persistent"] = True
                notes_list.append(d)
        except Exception as e:
            logger.warning("MongoDB find failed for notes: %s", str(e))

    if not notes_list:
        for n in _in_memory_notes.values():
            if n.get("user_id") == user_id:
                if lead_id and n.get("lead_id") != lead_id:
                    continue
                item = dict(n)
                item["storage_mode"] = "temporary_demo_storage"
                item["is_persistent"] = False
                notes_list.append(item)
        notes_list.sort(key=lambda x: x.get("created_at", ""), reverse=True)

    # In-memory search filtering if query provided
    if search and search.strip():
        s = search.strip().lower()
        notes_list = [
            n for n in notes_list
            if s in (n.get("title") or "").lower()
            or s in (n.get("processed_content") or "").lower()
            or s in (n.get("original_transcript") or "").lower()
            or s in (n.get("customer_name") or "").lower()
        ]

    return [NoteResponse(**n) for n in notes_list[:limit]]


def get_note_by_id(note_id: str, user_id: str) -> Optional[NoteResponse]:
    col = get_notes_collection()
    if col is not None and is_mongo_connected():
        try:
            d = col.find_one({"note_id": note_id, "user_id": user_id})
            if d:
                d.pop("_id", None)
                d["storage_mode"] = "persistent_mongodb"
                d["is_persistent"] = True
                return NoteResponse(**d)
        except Exception:
            pass

    n = _in_memory_notes.get(note_id)
    if n and n.get("user_id") == user_id:
        return NoteResponse(**n)
    return None


def update_note(note_id: str, update_in: NoteUpdate, user_id: str) -> Optional[NoteResponse]:
    now = _now_iso()
    existing = get_note_by_id(note_id, user_id)
    if not existing:
        return None

    update_data = {k: v for k, v in update_in.model_dump(exclude_unset=True).items() if v is not None}
    if not update_data:
        return existing

    update_data["updated_at"] = now

    col = get_notes_collection()
    if col is not None and is_mongo_connected():
        try:
            col.update_one(
                {"note_id": note_id, "user_id": user_id},
                {"$set": update_data}
            )
        except Exception as e:
            logger.error("Failed to update note in MongoDB: %s", str(e))

    if note_id in _in_memory_notes and _in_memory_notes[note_id].get("user_id") == user_id:
        _in_memory_notes[note_id].update(update_data)

    return get_note_by_id(note_id, user_id)


def delete_note(note_id: str, user_id: str) -> bool:
    deleted = False
    col = get_notes_collection()
    if col is not None and is_mongo_connected():
        try:
            res = col.delete_one({"note_id": note_id, "user_id": user_id})
            deleted = res.deleted_count > 0
        except Exception:
            deleted = False

    if note_id in _in_memory_notes and _in_memory_notes[note_id].get("user_id") == user_id:
        del _in_memory_notes[note_id]
        deleted = True

    return deleted


def _parse_bullet_points_fallback(text: str) -> List[str]:
    """Extracts organized bullet items from text deterministically without AI hallucination."""
    # Split text by periods, commas, 'and', 'also', 'furthermore'
    clean_text = text.strip()
    # Normalize customer names and preamble if present
    # e.g. "Ramesh prefers the second floor, an east-facing flat, car parking and a balcony. He does not want a ground-floor property."
    # Split by sentences or clauses
    clauses = re.split(r'[;\.\n]|\band\b|\balso\b', clean_text, flags=re.IGNORECASE)
    points = []
    for c in clauses:
        c_clean = c.strip()
        # Remove leading "he prefers", "she wants", "customer wants", "prefers", "wants"
        c_clean = re.sub(r'^(?:[A-Za-z]+\s+(?:prefers|wants|needs|requires|requested|mentioned)|(?:he|she|they|client|customer)\s+(?:prefers|wants|needs|requires|does\s+not\s+want|doesn\'t\s+want|avoids))\s*', '', c_clean, flags=re.IGNORECASE).strip()
        if len(c_clean) > 3 and c_clean.lower() not in ("the", "that", "a", "an", "and"):
            # Capitalize first letter
            formatted_point = c_clean[0].upper() + c_clean[1:]
            points.append(formatted_point)
    
    if not points:
        points = [clean_text]
    return points


async def process_voice_note_nlp(transcript: str, user_id: str) -> Dict[str, Any]:
    """
    Processes a dictated voice note into a structured note (title + bullet points).
    Automatically detects spoken language, preserves customer names, and extracts bullet requirements.
    Matches referenced customer name against the authenticated user's existing leads.
    """
    clean_transcript = transcript.strip()
    det_lang = detect_language_and_script(clean_transcript)
    detected_language = det_lang["language"]

    # Match customer name if mentioned
    # Common real estate names or capitalized names
    user_leads = lead_service.get_all_leads(user_id=user_id, limit=200)
    matched_lead = None
    matched_name = None

    for lead in user_leads:
        lead_first_name = lead.customer_name.split()[0].lower()
        if re.search(r'\b' + re.escape(lead_first_name) + r'\b', clean_transcript, re.IGNORECASE):
            matched_lead = lead
            matched_name = lead.customer_name
            break

    # If no lead matched yet, inspect for standard name match
    if not matched_name:
        name_match = re.search(r'\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\b', clean_transcript)
        if name_match:
            cand = name_match.group(1).title()
            if cand.lower() not in ("second", "first", "third", "floor", "flat", "plot", "villa", "east", "west", "north", "south", "facing", "car", "parking", "balcony"):
                matched_name = cand
                # Check if this candidate matches an existing user lead
                matching = lead_service.find_lead_by_name(cand, user_id=user_id)
                if matching:
                    matched_lead = matching
                    matched_name = matching.customer_name

    # Try Gemini AI structuring if API key configured
    if GEMINI_API_KEY and _HAS_GENAI_SDK:
        try:
            import json
            import asyncio

            def _call_gemini():
                client = genai.Client(api_key=GEMINI_API_KEY)
                prompt = (
                    "You are a real estate CRM assistant. A broker dictated an observation or extra customer requirement.\n"
                    "Extract ONLY what was explicitly mentioned without inventing anything.\n"
                    f"Spoken text: \"{clean_transcript}\"\n\n"
                    "Return ONLY JSON with these fields:\n"
                    "{\n"
                    "  \"customer_name\": \"<extracted name or null>\",\n"
                    "  \"title\": \"<short professional note title, e.g. 'Ramesh — Additional Property Requirements'>\",\n"
                    "  \"bullet_points\": [\"<point 1>\", \"<point 2>\", ...]\n"
                    "}"
                )
                return client.models.generate_content(
                    model=GEMINI_MODEL,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        temperature=0.1,
                        response_mime_type="application/json"
                    )
                )

            res = await asyncio.wait_for(asyncio.to_thread(_call_gemini), timeout=6.0)
            parsed = json.loads(res.text)
            title = parsed.get("title")
            points = parsed.get("bullet_points") or []
            content_bullets = "\n".join(f"- {p}" if not p.startswith("-") else p for p in points)
            ai_name = parsed.get("customer_name") or matched_name

            if not matched_lead and ai_name:
                cand_lead = lead_service.find_lead_by_name(ai_name, user_id=user_id)
                if cand_lead:
                    matched_lead = cand_lead

            return {
                "title": title or (f"{ai_name} — Additional Requirements" if ai_name else "Customer Note"),
                "processed_content": content_bullets if content_bullets else clean_transcript,
                "original_transcript": clean_transcript,
                "detected_language": detected_language,
                "customer_name": matched_lead.customer_name if matched_lead else (ai_name or matched_name),
                "lead_id": matched_lead.lead_id if matched_lead else None,
                "is_ai_processed": True
            }
        except Exception as e:
            logger.warning("Gemini voice note processing fell back to local extractor: %s", str(e))

    # Deterministic fallback (no AI key or timeout)
    points = _parse_bullet_points_fallback(clean_transcript)
    formatted_content = "\n".join(f"- {p}" for p in points)
    prefix_name = matched_lead.customer_name if matched_lead else matched_name
    title = f"{prefix_name} — Additional Property Requirements" if prefix_name else "Additional Customer Requirements"

    return {
        "title": title,
        "processed_content": formatted_content,
        "original_transcript": clean_transcript,
        "detected_language": detected_language,
        "customer_name": matched_lead.customer_name if matched_lead else matched_name,
        "lead_id": matched_lead.lead_id if matched_lead else None,
        "is_ai_processed": False
    }
