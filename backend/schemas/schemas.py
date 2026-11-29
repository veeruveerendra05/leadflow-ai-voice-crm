from pydantic import BaseModel, Field, model_validator
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum


class LeadStatus(str, Enum):
    NEW = "NEW"
    CONTACTED = "CONTACTED"
    HOT = "HOT"
    WARM = "WARM"
    COLD = "COLD"
    CLOSED_WON = "CLOSED_WON"
    CLOSED_LOST = "CLOSED_LOST"


class IntentType(str, Enum):
    CREATE_LEAD = "CREATE_LEAD"
    UPDATE_LEAD = "UPDATE_LEAD"
    SEARCH_LEADS = "SEARCH_LEADS"
    GET_LEAD_DETAILS = "GET_LEAD_DETAILS"
    SCHEDULE_FOLLOWUP = "SCHEDULE_FOLLOWUP"
    RESCHEDULE_FOLLOWUP = "RESCHEDULE_FOLLOWUP"
    COMPLETE_FOLLOWUP = "COMPLETE_FOLLOWUP"
    GET_FOLLOWUPS = "GET_FOLLOWUPS"
    UPDATE_LEAD_STATUS = "UPDATE_LEAD_STATUS"
    ADD_NOTE = "ADD_NOTE"
    MULTIPLE_ACTIONS = "MULTIPLE_ACTIONS"
    DELETE_LEAD = "DELETE_LEAD"
    UNKNOWN = "UNKNOWN"


# --- Lead Schemas ---
class LeadBase(BaseModel):
    customer_name: str = Field(..., min_length=1, description="Customer or prospect full name")
    phone: Optional[str] = Field(None, description="Contact phone number")
    property_type: Optional[str] = Field("Apartment", description="e.g. Apartment, Villa, Plot, Commercial")
    configuration: Optional[str] = Field(None, description="e.g. 2 BHK, 3 BHK, 4 BHK, 300 sq yds plot")
    location: Optional[str] = Field(None, description="Preferred locality/city, e.g. Guntur, Madhapur, Vijayawada")
    budget_inr: Optional[float] = Field(None, description="Estimated budget in Indian Rupees")
    budget_formatted: Optional[str] = Field(None, description="Display budget e.g. ₹45 Lakhs, ₹1.35 Cr")
    requirements: Optional[str] = Field(None, description="Specific details, notes, amenities")
    status: LeadStatus = Field(default=LeadStatus.NEW)
    source: Optional[str] = Field("Voice Assistant", description="Wispr Flow, Voice Assistant, Manual")
    language: Optional[str] = Field("English", description="English, Tenglish, Hinglish")


class LeadCreate(LeadBase):
    pass


class LeadUpdate(BaseModel):
    customer_name: Optional[str] = None
    phone: Optional[str] = None
    property_type: Optional[str] = None
    configuration: Optional[str] = None
    location: Optional[str] = None
    budget_inr: Optional[float] = None
    budget_formatted: Optional[str] = None
    requirements: Optional[str] = None
    status: Optional[LeadStatus] = None
    language: Optional[str] = None


class LeadResponse(LeadBase):
    lead_id: str
    user_id: str = "broker_1"
    created_at: str
    updated_at: str
    storage_mode: str = Field(default="temporary_demo_storage", description="'persistent_mongodb' or 'temporary_demo_storage'")
    is_persistent: bool = Field(default=False, description="True only if permanently written to MongoDB Atlas")


# --- Followup Schemas ---
class FollowupStatus(str, Enum):
    PENDING = "PENDING"
    COMPLETED = "COMPLETED"
    RESCHEDULED = "RESCHEDULED"
    OVERDUE = "OVERDUE"


class FollowupCreate(BaseModel):
    lead_id: Optional[str] = None
    customer_name: str
    phone: Optional[str] = None
    scheduled_at: str = Field(..., description="ISO 8601 or formatted date/time for follow-up")
    notes: Optional[str] = None
    priority: Optional[str] = "medium"


class FollowupUpdate(BaseModel):
    scheduled_at: Optional[str] = None
    notes: Optional[str] = None
    status: Optional[FollowupStatus] = None
    priority: Optional[str] = None
    completed_at: Optional[str] = None
    updated_at: Optional[str] = None


class FollowupResponse(BaseModel):
    followup_id: str
    user_id: str = "broker_1"
    lead_id: Optional[str] = None
    customer_name: str
    phone: Optional[str] = None
    scheduled_at: str
    status: FollowupStatus
    notes: Optional[str] = None
    priority: str = "medium"
    created_at: str
    completed_at: Optional[str] = None
    updated_at: Optional[str] = None
    storage_mode: str = Field(default="temporary_demo_storage", description="'persistent_mongodb' or 'temporary_demo_storage'")
    is_persistent: bool = Field(default=False, description="True only if permanently written to MongoDB Atlas")


# --- Voice & AI Schemas ---
class VoiceProcessRequest(BaseModel):
    transcript: str = Field(..., min_length=1, description="Captured spoken text from Wispr Flow or speech API")
    language: Optional[str] = Field("auto", description="Detected or requested language (auto by default)")
    client_timestamp: Optional[str] = Field(None, description="ISO timestamp of client's local time")
    context_customer_name: Optional[str] = Field(None, description="Active conversational customer name context")
    context_lead_id: Optional[str] = Field(None, description="Active conversational lead ID context")


class ExtractedEntities(BaseModel):
    customer_name: Optional[str] = None
    phone: Optional[str] = None
    property_type: Optional[str] = None
    configuration: Optional[str] = None
    location: Optional[str] = None
    budget_inr: Optional[float] = None
    budget_formatted: Optional[str] = None
    requirements: Optional[str] = None
    follow_up_at: Optional[str] = None
    lead_status: Optional[str] = None
    action_notes: Optional[str] = None


class VoiceProcessResponse(BaseModel):
    transcript: str
    language: str = Field(default="auto", description="Input language mode")
    detected_language: str = Field(default="English", description="Automatically detected spoken language or dialect (e.g. Telugu, Tenglish, Hindi, Hinglish, Tamil, Spanish, French, English)")
    detected_language_code: str = Field(default="en-IN", description="BCP-47 language code for TTS (e.g. te-IN, hi-IN, en-IN, ta-IN, es-ES, fr-FR)")
    detected_script: str = Field(default="latin", description="'native', 'transliterated', or 'latin'")
    intent: IntentType
    confidence: float
    entities: ExtractedEntities
    clarification_needed: bool = False
    clarification_question: Optional[str] = None
    speech_summary: str
    preview_data: Dict[str, Any] = Field(default_factory=dict)
    sub_actions: Optional[List[Dict[str, Any]]] = Field(default=None, description="List of sub-actions for MULTIPLE_ACTIONS intent")
    active_context: Optional[Dict[str, Any]] = Field(default=None, description="Customer or lead context established by this command")
    ai_provider: str = Field(default="deterministic_multilingual_nlp", description="'gemini-2.5-flash' or 'deterministic_multilingual_nlp'")
    is_live_gemini: bool = Field(default=False, description="True if generated by real Gemini API call")


class VoiceExecuteRequest(BaseModel):
    intent: IntentType
    entities: ExtractedEntities
    confirmed: bool = True
    transcript: Optional[str] = None
    sub_actions: Optional[List[Dict[str, Any]]] = None
    context_customer_name: Optional[str] = None
    context_lead_id: Optional[str] = None
    detected_language: Optional[str] = Field(default="English", description="Detected language from process turn")
    detected_language_code: Optional[str] = Field(default="en-IN", description="BCP-47 code for voice TTS feedback")


class VoiceExecuteResponse(BaseModel):
    success: bool
    intent: IntentType
    action_performed: str
    speech_feedback: str
    data: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    executed_actions: Optional[List[str]] = None
    active_context: Optional[Dict[str, Any]] = None
    detected_language: Optional[str] = None
    detected_language_code: Optional[str] = None
    storage_mode: str = Field(default="temporary_demo_storage", description="'persistent_mongodb' or 'temporary_demo_storage'")
    is_persistent: bool = Field(default=False, description="True only if permanently written to MongoDB Atlas")


class AIProviderStatusResponse(BaseModel):
    provider: str
    model: str
    configured: bool
    status: str
    message: str


# --- Activity & Analytics Schemas ---
class ActivityResponse(BaseModel):
    activity_id: str
    user_id: str = "broker_1"
    lead_id: Optional[str] = None
    customer_name: Optional[str] = None
    intent: str
    action: str
    result: str
    transcript: Optional[str] = None
    created_at: str


class DashboardStatsResponse(BaseModel):
    total_leads: int
    new_leads: int
    hot_leads: int
    total_followups: int = 0
    upcoming_followups: int
    pending_followups: int = 0
    completed_followups: int
    lead_status_distribution: Dict[str, int]
    recent_leads: List[LeadResponse]
    today_tasks: List[FollowupResponse]
    database_connected: bool
    storage_type: str
    is_persistent: bool = False


# --- Authentication & User Schemas ---
class UserRegister(BaseModel):
    email: str = Field(..., min_length=3, max_length=100, description="Valid email address")
    password: str = Field(..., min_length=6, description="Password (at least 6 characters)")
    name: Optional[str] = Field(None, max_length=100, description="Full name or Broker name")
    full_name: Optional[str] = Field(None, max_length=100, description="Alias for name")
    agency_name: Optional[str] = Field(None, max_length=150, description="Real estate agency or consultancy name")

    @model_validator(mode="before")
    @classmethod
    def resolve_name(cls, values):
        if isinstance(values, dict):
            if not values.get("name") and values.get("full_name"):
                values["name"] = values["full_name"]
            elif not values.get("name"):
                values["name"] = "Broker"
        return values


class UserLogin(BaseModel):
    email: str = Field(..., min_length=3, max_length=100)
    password: str = Field(..., min_length=1)


class UserResponse(BaseModel):
    user_id: str
    email: str
    name: str
    agency_name: Optional[str] = None
    created_at: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


# --- Customer Notes Schemas ---
class NoteBase(BaseModel):
    title: str = Field(..., min_length=1, max_length=200, description="Headline or customer topic")
    original_transcript: Optional[str] = Field(None, description="Original verbatim transcript")
    processed_content: str = Field(..., description="Organized note content, bullet points or observations")
    lead_id: Optional[str] = Field(None, description="Optional linked customer lead ID")
    customer_name: Optional[str] = Field(None, description="Optional customer name")
    detected_language: Optional[str] = Field("English", description="Language of original voice input")


class NoteCreate(NoteBase):
    pass


class NoteUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=200)
    processed_content: Optional[str] = None
    original_transcript: Optional[str] = None
    lead_id: Optional[str] = None
    customer_name: Optional[str] = None


class NoteResponse(NoteBase):
    note_id: str
    user_id: str
    created_at: str
    updated_at: str
    is_persistent: bool = False
    storage_mode: str = "persistent_mongodb"


class ProcessVoiceNoteRequest(BaseModel):
    transcript: str = Field(..., min_length=1, description="Voice transcript or dictated customer note")
    language: Optional[str] = Field("auto", description="Spoken language or 'auto'")


class ProcessVoiceNoteResponse(BaseModel):
    title: str
    processed_content: str
    original_transcript: str
    detected_language: str
    customer_name: Optional[str] = None
    lead_id: Optional[str] = None
    is_ai_processed: bool = False

