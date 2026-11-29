import logging
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, HTTPException, Query, status, Depends

from schemas.schemas import (
    NoteCreate, 
    NoteUpdate, 
    NoteResponse, 
    ProcessVoiceNoteRequest, 
    ProcessVoiceNoteResponse
)
import services.note_service as note_service
import services.activity_service as activity_service
from routes.auth import get_current_user

logger = logging.getLogger("notes_routes")

router = APIRouter(prefix="/api/notes", tags=["Customer Notes"])


@router.get("", response_model=List[NoteResponse])
def list_notes(
    search: Optional[str] = Query(None, description="Search query in note title, content, or customer"),
    lead_id: Optional[str] = Query(None, description="Filter notes by associated customer lead ID"),
    limit: int = Query(100, ge=1, le=500),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """List customer notes strictly scoped to the authenticated user."""
    user_id = current_user["user_id"]
    return note_service.get_all_notes(
        user_id=user_id,
        search=search,
        lead_id=lead_id,
        limit=limit
    )


@router.post("", response_model=NoteResponse, status_code=status.HTTP_201_CREATED)
def create_note(
    note_in: NoteCreate,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Create a new note belonging to the authenticated user."""
    user_id = current_user["user_id"]
    new_note = note_service.create_note(note_in, user_id=user_id)
    
    activity_service.log_activity(
        intent="ADD_NOTE",
        action=f"Saved note: '{new_note.title}'" + (f" for {new_note.customer_name}" if new_note.customer_name else ""),
        customer_name=new_note.customer_name or "General Note",
        lead_id=new_note.lead_id,
        result="SUCCESS",
        transcript=new_note.original_transcript,
        user_id=user_id
    )
    return new_note


@router.get("/{note_id}", response_model=NoteResponse)
def get_note(
    note_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Retrieve a single note verifying user ownership."""
    user_id = current_user["user_id"]
    note = note_service.get_note_by_id(note_id, user_id=user_id)
    if not note:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, 
            detail=f"Note with id '{note_id}' not found or access denied"
        )
    return note


@router.put("/{note_id}", response_model=NoteResponse)
def update_note(
    note_id: str,
    update_in: NoteUpdate,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Update note details verifying user ownership."""
    user_id = current_user["user_id"]
    existing = note_service.get_note_by_id(note_id, user_id=user_id)
    if not existing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, 
            detail=f"Note with id '{note_id}' not found or access denied"
        )

    updated = note_service.update_note(note_id, update_in, user_id=user_id)
    activity_service.log_activity(
        intent="ADD_NOTE",
        action=f"Updated note: '{updated.title}'",
        customer_name=updated.customer_name or "General Note",
        lead_id=updated.lead_id,
        result="SUCCESS",
        user_id=user_id
    )
    return updated


@router.delete("/{note_id}")
def delete_note(
    note_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Delete a note verifying user ownership."""
    user_id = current_user["user_id"]
    existing = note_service.get_note_by_id(note_id, user_id=user_id)
    if not existing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, 
            detail=f"Note with id '{note_id}' not found or access denied"
        )

    success = note_service.delete_note(note_id, user_id=user_id)
    if not success:
        raise HTTPException(status_code=500, detail="Failed to delete note")

    activity_service.log_activity(
        intent="DELETE_LEAD",
        action=f"Deleted note: '{existing.title}'",
        customer_name=existing.customer_name or "General Note",
        lead_id=existing.lead_id,
        result="SUCCESS",
        user_id=user_id
    )
    return {"success": True, "message": f"Note '{note_id}' deleted successfully."}


@router.post("/process-voice", response_model=ProcessVoiceNoteResponse)
async def process_voice_note(
    request: ProcessVoiceNoteRequest,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Processes dictated voice notes using Gemini NLP (or local fallback).
    Extracts customer preferences, organizes content into bullet points, generates note title,
    and matches against existing leads without automatically creating tasks or leads.
    """
    user_id = current_user["user_id"]
    res = await note_service.process_voice_note_nlp(request.transcript, user_id=user_id)
    return ProcessVoiceNoteResponse(**res)
