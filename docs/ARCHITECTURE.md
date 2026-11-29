# 🏗️ LeadFlow AI — System Architecture & Data Flow

This document details the architectural design, entity relationships, and voice-to-CRM pipeline for **LeadFlow AI**.

---

## 1. High-Level Architecture Overview

```
 ┌─────────────────────────────────────────────────────────────┐
 │                      FIELD BROKER                           │
 │        (At Construction Site / In Transit / On Phone)       │
 └──────────────────────────────┬──────────────────────────────┘
                                │ Speaks in Tenglish / Hinglish / English
                                ▼
 ┌─────────────────────────────────────────────────────────────┐
 │                 VOICE CAPTURE INTERFACE                     │
 │  • Wispr Flow Dictation Streaming                           │
 │  • Web Speech API (Microphone Fallback)                     │
 └──────────────────────────────┬──────────────────────────────┘
                                │ Unstructured Transcript
                                ▼
 ┌─────────────────────────────────────────────────────────────┐
 │             FASTAPI BACKEND (/api/voice/process)            │
 │                                                             │
 │   ┌──────────────────────┐      ┌────────────────────────┐  │
 │   │  Google Gemini 1.5   │      │   Deterministic NLP    │  │
 │   │  Flash (Cloud API)   │ ◄──► │   Engine (Zero-Fail)   │  │
 │   └──────────────────────┘      └────────────────────────┘  │
 │                                                             │
 │   • Intent Classifier (CREATE, UPDATE, SCHEDULE, SEARCH)    │
 │   • Entity Extractor (Name, Locality, Config, Budget)       │
 │   • Indian Budget Normalizer (Lakhs, Crores -> INR)         │
 │   • Relative Date Normalizer (repu, kal -> IST Datetime)    │
 │   • Ambiguity & Clarification Detector                      │
 └──────────────────────────────┬──────────────────────────────┘
                                │ Structured Preview JSON
                                ▼
 ┌─────────────────────────────────────────────────────────────┐
 │                HUMAN-IN-THE-LOOP PREVIEW                    │
 │  • Broker reviews extracted fields                          │
 │  • Clarification banner displayed if data is missing        │
 │  • Broker confirms action with 1-click                      │
 └──────────────────────────────┬──────────────────────────────┘
                                │ POST /api/voice/execute
                                ▼
 ┌─────────────────────────────────────────────────────────────┐
 │              PERSISTENCE & AUTOMATION ENGINE                │
 │                                                             │
 │  ┌─────────────────────────┐     ┌───────────────────────┐  │
 │  │      MongoDB Atlas      │ ◄─► │  Thread-Safe In-Mem   │  │
 │  │    (leadflow_db)        │     │  Mirror Cache         │  │
 │  └─────────────────────────┘     └───────────────────────┘  │
 │                                                             │
 │  • `leads` collection: Persists contact & property criteria │
 │  • `followups` collection: Schedules call/visit reminder    │
 │  • `activities` collection: Logs complete audit trail       │
 └──────────────────────────────┬──────────────────────────────┘
                                │ Natural Speech Response
                                ▼
 ┌─────────────────────────────────────────────────────────────┐
 │               TEXT-TO-SPEECH (TTS) CONFIRMATION             │
 │  • Browser synthesizes natural audio confirmation           │
 │  • Broker hears verification immediately hands-free         │
 └─────────────────────────────────────────────────────────────┘
```

---

## 2. Voice Pipeline State Transition

```
  [Unstructured Speech]
           │
           ▼
  (Step 1: Dictation via Wispr Flow)
           │
           ▼
  (Step 2: Dual-Mode NLP Extraction)
      ├── Primary: Google Gemini 1.5 Flash with JSON Schema
      └── Secondary: Deterministic Indian Real Estate NLP Parser
           │
           ▼
  (Step 3: Validation & Ambiguity Gate)
      ├── If Ambiguous -> Clarification Alert Banner (Requests missing info)
      └── If Clear     -> Renders Structured Preview Card
           │
           ▼
  (Step 4: Broker Confirmation)
           │
           ▼
  (Step 5: Execution in CRM)
      ├── Creates Lead Record
      ├── Auto-schedules Follow-up Task (Asia/Kolkata timezone)
      └── Logs Audit Event
           │
           ▼
  (Step 6: Audio Speech Feedback via TTS)
```

---

## 3. Database Schema & Collections

### Collection: `leads`
```json
{
  "_id": "ObjectId(...)",
  "lead_id": "LEAD-101",
  "user_id": "broker_1",
  "customer_name": "Srinivas Rao Garu",
  "phone": "+91 98480 12345",
  "property_type": "Apartment",
  "configuration": "3 BHK",
  "location": "Madhapur, Hyderabad",
  "budget_inr": 13500000,
  "budget_formatted": "₹1.35 Cr",
  "requirements": "East-facing, Gated community, Sunday site visit",
  "status": "HOT",
  "source": "Wispr Flow Note",
  "language": "Tenglish",
  "created_at": "2026-11-28T10:30:00+05:30",
  "updated_at": "2026-11-28T10:30:00+05:30"
}
```

### Collection: `followups`
```json
{
  "_id": "ObjectId(...)",
  "followup_id": "FUP-201",
  "user_id": "broker_1",
  "lead_id": "LEAD-101",
  "customer_name": "Srinivas Rao Garu",
  "phone": "+91 98480 12345",
  "scheduled_at": "2026-11-29T10:00:00+05:30",
  "status": "PENDING",
  "notes": "Confirm Sunday 10am Madhapur site visit with family",
  "priority": "high",
  "created_at": "2026-11-28T10:35:00+05:30"
}
```

### Collection: `activities`
```json
{
  "_id": "ObjectId(...)",
  "activity_id": "ACT-301",
  "user_id": "broker_1",
  "lead_id": "LEAD-101",
  "customer_name": "Srinivas Rao Garu",
  "intent": "CREATE_LEAD",
  "action": "Created 3BHK Lead in Madhapur (₹1.35 Cr)",
  "result": "SUCCESS",
  "transcript": "Ramesh Garu phone chesaaru, Madhapur lo 3BHK flat kavali...",
  "created_at": "2026-11-28T10:30:00+05:30"
}
```
