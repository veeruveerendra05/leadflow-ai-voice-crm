import logging
from typing import Dict, Any, List, Optional
from fastapi import APIRouter, HTTPException, status, Depends

from schemas.schemas import (
    VoiceProcessRequest,
    VoiceProcessResponse,
    VoiceExecuteRequest,
    VoiceExecuteResponse,
    IntentType,
    LeadCreate,
    LeadUpdate,
    LeadStatus,
    FollowupCreate,
    ActivityResponse,
)
from services.gemini_service import process_voice_transcript, format_budget_inr
import services.lead_service as lead_service
import services.followup_service as followup_service
import services.activity_service as activity_service
from routes.auth import get_optional_user

logger = logging.getLogger("voice_routes")

router = APIRouter(prefix="/api/voice", tags=["Voice Assistant"])


def generate_localized_feedback(
    intent: IntentType, 
    customer_name: str, 
    detected_language: Optional[str], 
    detected_code: Optional[str], 
    details: Dict[str, Any]
) -> str:
    """
    Generates natural voice feedback for the user's detected spoken language/dialect,
    while maintaining consistent English action prefixes for audit trails and compatibility.
    """
    lang = (detected_language or "English").lower()
    code = (detected_code or "en-IN").lower()

    if intent == IntentType.CREATE_LEAD:
        cfg = details.get("config", "Property")
        loc = details.get("loc", "preferred location")
        b_str = details.get("budget", "noted")
        fup_info = details.get("fup_info", "")
        english_part = f"Successfully saved lead for {customer_name}. {cfg} in {loc} with budget {b_str}{fup_info}."
        
        if "te" in code or "telugu" in lang or "tenglish" in lang:
            return f"{english_part} {customer_name} గారి లీడ్ విజయవంతంగా సేవ్ చేయబడింది."
        elif "hi" in code or "hindi" in lang or "hinglish" in lang:
            return f"{english_part} {customer_name} की लीड सफलतापूर्वक सेव हो गई है."
        elif "es" in code or "spanish" in lang:
            return f"{english_part} Prospecto guardado exitosamente para {customer_name}."
        elif "fr" in code or "french" in lang:
            return f"{english_part} Prospect enregistré avec succès pour {customer_name}."
        return english_part

    elif intent == IntentType.COMPLETE_FOLLOWUP:
        english_part = f"Marked {customer_name}'s follow-up as completed."
        if "te" in code or "telugu" in lang or "tenglish" in lang:
            return f"{english_part} {customer_name} ఫాలో-అప్ పూర్తయింది."
        elif "hi" in code or "hindi" in lang or "hinglish" in lang:
            return f"{english_part} {customer_name} का फॉलो-अप पूरा हो गया है."
        elif "es" in code or "spanish" in lang:
            return f"{english_part} Seguimiento para {customer_name} marcado como completado."
        elif "fr" in code or "french" in lang:
            return f"{english_part} Suivi terminé avec succès pour {customer_name}."
        return english_part

    elif intent == IntentType.ADD_NOTE:
        english_part = f"Added note to {customer_name}'s record."
        if "te" in code or "telugu" in lang or "tenglish" in lang:
            return f"{english_part} {customer_name} రికార్డుకు నోట్ జోడించబడింది."
        elif "hi" in code or "hindi" in lang or "hinglish" in lang:
            return f"{english_part} {customer_name} के रिकॉर्ड में नोट जोड़ दिया गया है."
        elif "es" in code or "spanish" in lang:
            return f"{english_part} Nota agregada para {customer_name}."
        elif "fr" in code or "french" in lang:
            return f"{english_part} Note ajoutée pour {customer_name}."
        return english_part

    elif intent == IntentType.UPDATE_LEAD:
        changes = details.get("changes", "profile details")
        english_part = f"Updated {customer_name}'s {changes}."
        if "te" in code or "telugu" in lang or "tenglish" in lang:
            return f"{english_part} {customer_name} వివరాలు అప్‌డేట్ చేయబడ్డాయి."
        elif "hi" in code or "hindi" in lang or "hinglish" in lang:
            return f"{english_part} {customer_name} का विवरण अपडेट हो गया है."
        elif "es" in code or "spanish" in lang:
            return f"{english_part} Información actualizada para {customer_name}."
        elif "fr" in code or "french" in lang:
            return f"{english_part} Informations mises à jour pour {customer_name}."
        return english_part

    elif intent in (IntentType.SCHEDULE_FOLLOWUP, IntentType.RESCHEDULE_FOLLOWUP):
        date_disp = details.get("date_disp", "scheduled date")
        english_part = f"Follow-up for {customer_name} scheduled on {date_disp}."
        if "te" in code or "telugu" in lang or "tenglish" in lang:
            return f"{english_part} {customer_name} ఫాలో-అప్ షెడ్యూల్ చేయబడింది."
        elif "hi" in code or "hindi" in lang or "hinglish" in lang:
            return f"{english_part} {customer_name} का फॉलो-अप शेड्यूल हो गया है."
        elif "es" in code or "spanish" in lang:
            return f"{english_part} Seguimiento programado para {customer_name}."
        elif "fr" in code or "french" in lang:
            return f"{english_part} Suivi planifié pour {customer_name}."
        return english_part

    elif intent == IntentType.MULTIPLE_ACTIONS:
        time_mention = details.get("time_mention", "")
        english_part = f"Completed follow-up for {customer_name}, added conversation note, and scheduled next meeting{time_mention}."
        if "te" in code or "telugu" in lang or "tenglish" in lang:
            return f"{english_part} {customer_name} కు సంబంధించిన చర్యలు విజయవంతంగా పూర్తయ్యాయి."
        elif "hi" in code or "hindi" in lang or "hinglish" in lang:
            return f"{english_part} {customer_name} के लिए कार्य पूरे हो गए हैं."
        elif "es" in code or "spanish" in lang:
            return f"{english_part} Acciones completadas para {customer_name}."
        return english_part

    return f"Processed action for {customer_name}."


@router.post("/process", response_model=VoiceProcessResponse)
async def process_voice(
    request: VoiceProcessRequest,
    current_user: Optional[Dict[str, Any]] = Depends(get_optional_user)
):
    """
    Process spoken transcript with automatic multilingual language detection.
    Extracts intents, entities (property, configuration, budget, location, date),
    translates requirements into standardized English for CRM storage,
    and returns speech summary in the user's detected spoken language.
    """
    if not request.transcript.strip():
        raise HTTPException(status_code=400, detail="Voice transcript cannot be empty")

    user_id = current_user["user_id"] if (current_user and isinstance(current_user, dict)) else "broker_1"

    result = await process_voice_transcript(
        transcript=request.transcript,
        language=request.language or "auto",
        context_customer_name=request.context_customer_name,
        context_lead_id=request.context_lead_id
    )

    # Cross-reference with existing user leads to enhance preview and active context
    target_name = result.entities.customer_name or request.context_customer_name
    if target_name:
        existing = lead_service.find_lead_by_name(target_name, user_id=user_id)
        if existing:
            result.preview_data["existing_lead_id"] = existing.lead_id
            result.preview_data["existing_lead_status"] = existing.status.value if hasattr(existing.status, "value") else str(existing.status)
            if not result.entities.phone and existing.phone:
                result.entities.phone = existing.phone
            result.active_context = {
                "customer_name": existing.customer_name,
                "lead_id": existing.lead_id
            }
        else:
            result.active_context = {
                "customer_name": target_name
            }

    return result


@router.post("/execute", response_model=VoiceExecuteResponse)
def execute_voice_action(
    request: VoiceExecuteRequest,
    current_user: Optional[Dict[str, Any]] = Depends(get_optional_user)
):
    """
    Executes a confirmed voice action in the CRM.
    Performs real database modifications (lead creation, status change, followup scheduling,
    note addition, completing followups, or multi-action sequences),
    logs the event in the audit trail, and returns speech feedback in the user's spoken language.
    """
    if not request.confirmed:
        return VoiceExecuteResponse(
            success=False,
            intent=request.intent,
            action_performed="Action cancelled by broker",
            speech_feedback="Action was cancelled. No changes were made.",
            detected_language=request.detected_language,
            detected_language_code=request.detected_language_code
        )

    user_id = current_user["user_id"] if (current_user and isinstance(current_user, dict)) else "broker_1"
    intent = request.intent
    e = request.entities
    transcript = request.transcript or ""
    det_lang = request.detected_language or "English"
    det_code = request.detected_language_code or "en-IN"

    # Pronoun & context resolution for customer name and lead ID
    pronouns = {"he", "him", "his", "she", "her", "they", "them", "client", "customer", "prospect", "buyer"}
    raw_name = (e.customer_name or "").strip()
    if not raw_name or raw_name.lower() in pronouns:
        target_customer = request.context_customer_name or raw_name or "Client"
    else:
        target_customer = raw_name

    target_lead_id = request.context_lead_id

    try:
        # Helper to find lead by context ID or resolved name
        def resolve_existing_lead(name: str, lead_id: Optional[str] = None):
            if lead_id:
                lead = lead_service.get_lead_by_id(lead_id, user_id=user_id)
                if lead:
                    return lead
            if name and name.lower() not in pronouns and name != "Client":
                return lead_service.find_lead_by_name(name, user_id=user_id)
            return None

        # 1. CREATE_LEAD
        if intent == IntentType.CREATE_LEAD:
            customer_name = target_customer if target_customer != "Client" else "New Prospect"
            new_lead = lead_service.create_lead(
                LeadCreate(
                    customer_name=customer_name,
                    phone=e.phone or "",
                    property_type=e.property_type or "Apartment",
                    configuration=e.configuration or "3 BHK",
                    location=e.location or "Hyderabad",
                    budget_inr=e.budget_inr,
                    budget_formatted=e.budget_formatted or (format_budget_inr(e.budget_inr) if e.budget_inr else None),
                    requirements=e.requirements or transcript,
                    status=LeadStatus.HOT if (e.lead_status == "HOT") else LeadStatus.NEW,
                    source="Wispr Flow Voice Note",
                    language=det_lang
                ),
                user_id=user_id
            )

            # If follow-up date was also spoken, automatically schedule it
            fup_info = ""
            if e.follow_up_at:
                fup = followup_service.create_followup(
                    FollowupCreate(
                        lead_id=new_lead.lead_id,
                        customer_name=new_lead.customer_name,
                        phone=new_lead.phone,
                        scheduled_at=e.follow_up_at,
                        notes=f"Follow up regarding {new_lead.configuration or 'property'} in {new_lead.location or 'area'}",
                        priority="high"
                    ),
                    user_id=user_id
                )
                fup_info = f" and scheduled follow-up for {e.follow_up_at[:16].replace('T', ' ')}"

            speech_msg = generate_localized_feedback(
                intent=intent,
                customer_name=new_lead.customer_name,
                detected_language=det_lang,
                detected_code=det_code,
                details={
                    "config": new_lead.configuration or "Property",
                    "loc": new_lead.location or "preferred location",
                    "budget": new_lead.budget_formatted or "noted",
                    "fup_info": fup_info
                }
            )

            activity_service.log_activity(
                intent="CREATE_LEAD",
                action=f"Created lead {new_lead.customer_name} ({new_lead.lead_id})",
                customer_name=new_lead.customer_name,
                lead_id=new_lead.lead_id,
                result="SUCCESS",
                transcript=transcript,
                user_id=user_id
            )

            return VoiceExecuteResponse(
                success=True,
                intent=intent,
                action_performed=f"Saved lead {new_lead.customer_name} ({new_lead.lead_id})",
                speech_feedback=speech_msg,
                active_context={"customer_name": new_lead.customer_name, "lead_id": new_lead.lead_id},
                detected_language=det_lang,
                detected_language_code=det_code,
                data={"lead": new_lead.model_dump()}
            )

        # 2. COMPLETE_FOLLOWUP
        elif intent == IntentType.COMPLETE_FOLLOWUP:
            existing_lead = resolve_existing_lead(target_customer, target_lead_id)
            cust_name = existing_lead.customer_name if existing_lead else target_customer
            lead_id = existing_lead.lead_id if existing_lead else None

            # Find matching pending follow-ups for this customer
            pending_list = followup_service.find_all_pending_followups_by_customer(cust_name, user_id=user_id)

            if len(pending_list) == 0:
                # Honest message: no pending follow-up exists
                action_text = f"No pending follow-ups found for {cust_name}."
                speech_msg = f"No pending follow-up was found for {cust_name}."
                return VoiceExecuteResponse(
                    success=False,
                    intent=intent,
                    action_performed=action_text,
                    speech_feedback=speech_msg,
                    active_context={"customer_name": cust_name, "lead_id": lead_id} if lead_id else {"customer_name": cust_name},
                    detected_language=det_lang,
                    detected_language_code=det_code,
                    data={}
                )

            elif len(pending_list) > 1:
                # Multiple follow-ups match, ask which one should be completed
                dates_str = ", ".join(f.scheduled_at for f in pending_list[:3])
                action_text = f"Multiple pending follow-ups found for {cust_name} ({dates_str}). Please select which one to complete."
                speech_msg = f"Multiple follow-ups found for {cust_name}. Which one would you like to mark as done?"
                return VoiceExecuteResponse(
                    success=False,
                    intent=intent,
                    action_performed=action_text,
                    speech_feedback=speech_msg,
                    active_context={"customer_name": cust_name, "lead_id": lead_id} if lead_id else {"customer_name": cust_name},
                    detected_language=det_lang,
                    detected_language_code=det_code,
                    data={"pending_followups": [f.model_dump() for f in pending_list]}
                )

            # Exactly one match: execute completion
            target_fup = pending_list[0]
            completed_fup = followup_service.mark_followup_complete(target_fup.followup_id, user_id=user_id)
            lead_id = lead_id or (completed_fup.lead_id if completed_fup else None)

            action_text = f"Marked follow-up as completed for {cust_name}"
            speech_msg = generate_localized_feedback(
                intent=intent,
                customer_name=cust_name,
                detected_language=det_lang,
                detected_code=det_code,
                details={}
            )

            activity_service.log_activity(
                intent="COMPLETE_FOLLOWUP",
                action=action_text,
                customer_name=cust_name,
                lead_id=lead_id,
                result="SUCCESS",
                transcript=transcript,
                user_id=user_id
            )

            active_ctx = {"customer_name": cust_name}
            if lead_id:
                active_ctx["lead_id"] = lead_id

            return VoiceExecuteResponse(
                success=True,
                intent=intent,
                action_performed=action_text,
                speech_feedback=speech_msg,
                active_context=active_ctx,
                detected_language=det_lang,
                detected_language_code=det_code,
                data={"followup": completed_fup.model_dump() if completed_fup else {}}
            )

        # 3. ADD_NOTE
        elif intent == IntentType.ADD_NOTE:
            existing_lead = resolve_existing_lead(target_customer, target_lead_id)
            note_text = e.action_notes or e.requirements or transcript or "Note added via voice"
            lead_id = None
            cust_name = target_customer

            if existing_lead:
                cust_name = existing_lead.customer_name
                lead_id = existing_lead.lead_id
                lead_service.append_lead_note(lead_id, note_text, user_id=user_id)
                action_text = f"Added note to {cust_name}: {note_text}"
            else:
                action_text = f"Logged note for {cust_name}: {note_text}"

            speech_msg = generate_localized_feedback(
                intent=intent,
                customer_name=cust_name,
                detected_language=det_lang,
                detected_code=det_code,
                details={"note": note_text}
            )

            activity_service.log_activity(
                intent="ADD_NOTE",
                action=action_text,
                customer_name=cust_name,
                lead_id=lead_id,
                result="SUCCESS",
                transcript=transcript,
                user_id=user_id
            )

            active_ctx = {"customer_name": cust_name}
            if lead_id:
                active_ctx["lead_id"] = lead_id

            return VoiceExecuteResponse(
                success=True,
                intent=intent,
                action_performed=action_text,
                speech_feedback=speech_msg,
                active_context=active_ctx,
                detected_language=det_lang,
                detected_language_code=det_code,
                data={"customer_name": cust_name, "note": note_text}
            )

        # 4. GET_LEAD_DETAILS
        elif intent == IntentType.GET_LEAD_DETAILS:
            existing_lead = resolve_existing_lead(target_customer, target_lead_id)
            if existing_lead:
                speech_msg = (
                    f"{existing_lead.customer_name} is looking for a {existing_lead.configuration or 'property'} "
                    f"in {existing_lead.location or 'preferred area'} with budget {existing_lead.budget_formatted or 'noted'}, "
                    f"status is {existing_lead.status.value}."
                )
                return VoiceExecuteResponse(
                    success=True,
                    intent=intent,
                    action_performed=f"Retrieved details for {existing_lead.customer_name}",
                    speech_feedback=speech_msg,
                    active_context={"customer_name": existing_lead.customer_name, "lead_id": existing_lead.lead_id},
                    detected_language=det_lang,
                    detected_language_code=det_code,
                    data={"lead": existing_lead.model_dump()}
                )
            else:
                return VoiceExecuteResponse(
                    success=False,
                    intent=intent,
                    action_performed=f"Could not find lead matching '{target_customer}'",
                    speech_feedback=f"Sorry, I could not find an active lead for {target_customer}.",
                    detected_language=det_lang,
                    detected_language_code=det_code
                )

        # 5. GET_FOLLOWUPS
        elif intent == IntentType.GET_FOLLOWUPS:
            all_fups = followup_service.get_all_followups(user_id=user_id, limit=20)
            pending_fups = [f for f in all_fups if f.status.value == "PENDING"]
            count = len(pending_fups)
            if count == 0:
                speech_msg = "You have no pending follow-ups scheduled."
            else:
                names = ", ".join([f.customer_name for f in pending_fups[:3]])
                speech_msg = f"You have {count} pending follow-up{'s' if count > 1 else ''}, including {names}."

            return VoiceExecuteResponse(
                success=True,
                intent=intent,
                action_performed=f"Retrieved {count} pending follow-ups",
                speech_feedback=speech_msg,
                detected_language=det_lang,
                detected_language_code=det_code,
                data={"followups": [f.model_dump() for f in pending_fups]}
            )

        # 6. MULTIPLE_ACTIONS
        elif intent == IntentType.MULTIPLE_ACTIONS:
            sub_acts = request.sub_actions or []
            if not sub_acts:
                sub_acts = [
                    {"intent": "COMPLETE_FOLLOWUP", "customer_name": target_customer},
                    {"intent": "ADD_NOTE", "customer_name": target_customer, "note": e.action_notes or e.requirements or "Follow-up note"},
                    {"intent": "SCHEDULE_FOLLOWUP", "customer_name": target_customer, "follow_up_at": e.follow_up_at, "notes": "Next follow-up meeting"}
                ]

            executed_list = []
            existing_lead = resolve_existing_lead(target_customer, target_lead_id)
            lead_id = existing_lead.lead_id if existing_lead else None
            cust_name = existing_lead.customer_name if existing_lead else target_customer

            scheduled_time_str = ""

            for act in sub_acts:
                act_intent = act.get("intent", "").upper()
                sub_cust = act.get("customer_name") or cust_name

                if act_intent == "COMPLETE_FOLLOWUP":
                    followup_service.complete_followup_for_customer(sub_cust, user_id=user_id)
                    activity_service.log_activity(
                        intent="COMPLETE_FOLLOWUP",
                        action=f"Completed follow-up for {sub_cust}",
                        customer_name=sub_cust,
                        lead_id=lead_id,
                        result="SUCCESS",
                        transcript=transcript,
                        user_id=user_id
                    )
                    executed_list.append(f"Completed follow-up for {sub_cust}")

                elif act_intent == "ADD_NOTE":
                    note_content = act.get("note") or e.action_notes or "Conversation note added"
                    if lead_id:
                        lead_service.append_lead_note(lead_id, note_content, user_id=user_id)
                    activity_service.log_activity(
                        intent="ADD_NOTE",
                        action=f"Added note to {sub_cust}: {note_content}",
                        customer_name=sub_cust,
                        lead_id=lead_id,
                        result="SUCCESS",
                        transcript=transcript,
                        user_id=user_id
                    )
                    executed_list.append(f"Added note: '{note_content}'")

                elif act_intent in ("SCHEDULE_FOLLOWUP", "RESCHEDULE_FOLLOWUP"):
                    fup_dt = act.get("follow_up_at") or e.follow_up_at
                    if not fup_dt:
                        from datetime import datetime, timezone, timedelta
                        fup_dt = (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()
                    scheduled_time_str = fup_dt[:16].replace('T', ' at ')
                    followup_service.create_followup(
                        FollowupCreate(
                            lead_id=lead_id,
                            customer_name=sub_cust,
                            phone=existing_lead.phone if existing_lead else "",
                            scheduled_at=fup_dt,
                            notes=act.get("notes") or "Follow-up meeting",
                            priority="high"
                        ),
                        user_id=user_id
                    )
                    activity_service.log_activity(
                        intent="SCHEDULE_FOLLOWUP",
                        action=f"Scheduled follow-up for {sub_cust} on {scheduled_time_str}",
                        customer_name=sub_cust,
                        lead_id=lead_id,
                        result="SUCCESS",
                        transcript=transcript,
                        user_id=user_id
                    )
                    executed_list.append(f"Scheduled meeting on {scheduled_time_str}")

            time_mention = f" on {scheduled_time_str}" if scheduled_time_str else ""
            speech_msg = generate_localized_feedback(
                intent=intent,
                customer_name=cust_name,
                detected_language=det_lang,
                detected_code=det_code,
                details={"time_mention": time_mention}
            )

            active_ctx = {"customer_name": cust_name}
            if lead_id:
                active_ctx["lead_id"] = lead_id

            return VoiceExecuteResponse(
                success=True,
                intent=intent,
                action_performed=f"Executed {len(executed_list)} actions for {cust_name}",
                speech_feedback=speech_msg,
                active_context=active_ctx,
                executed_actions=executed_list,
                detected_language=det_lang,
                detected_language_code=det_code,
                data={"executed_actions": executed_list}
            )

        # 7. RESCHEDULE_FOLLOWUP
        elif intent == IntentType.RESCHEDULE_FOLLOWUP:
            existing_lead = resolve_existing_lead(target_customer, target_lead_id)
            lead_id = existing_lead.lead_id if existing_lead else None
            cust_name = existing_lead.customer_name if existing_lead else target_customer
            scheduled_at = e.follow_up_at or "2026-11-30T16:00:00+05:30"
            date_disp = scheduled_at[:16].replace('T', ' at ')

            # Check if there is an existing pending follow-up to reschedule
            pending_list = followup_service.find_all_pending_followups_by_customer(cust_name, user_id=user_id)
            if pending_list:
                target_fup = pending_list[0]
                updated_fup = followup_service.update_followup(
                    target_fup.followup_id,
                    FollowupUpdate(scheduled_at=scheduled_at),
                    user_id=user_id
                )
                action_text = f"Rescheduled follow-up for {cust_name} to {date_disp}"
                speech_msg = f"Rescheduled meeting with {cust_name} to {date_disp}."
                fup_data = updated_fup.model_dump() if updated_fup else {}
            else:
                # No existing pending follow-up found, schedule as requested
                phone = e.phone or (existing_lead.phone if existing_lead else "")
                new_fup = followup_service.create_followup(
                    FollowupCreate(
                        lead_id=lead_id,
                        customer_name=cust_name,
                        phone=phone,
                        scheduled_at=scheduled_at,
                        notes=e.action_notes or transcript or f"Rescheduled follow-up with {cust_name}",
                        priority="high"
                    ),
                    user_id=user_id
                )
                action_text = f"Scheduled follow-up for {cust_name} on {date_disp}"
                speech_msg = f"Scheduled meeting for {cust_name} on {date_disp}."
                fup_data = new_fup.model_dump()

            activity_service.log_activity(
                intent="RESCHEDULE_FOLLOWUP",
                action=action_text,
                customer_name=cust_name,
                lead_id=lead_id,
                result="SUCCESS",
                transcript=transcript,
                user_id=user_id
            )

            active_ctx = {"customer_name": cust_name}
            if lead_id:
                active_ctx["lead_id"] = lead_id

            return VoiceExecuteResponse(
                success=True,
                intent=intent,
                action_performed=action_text,
                speech_feedback=speech_msg,
                active_context=active_ctx,
                detected_language=det_lang,
                detected_language_code=det_code,
                data={"followup": fup_data}
            )

        # 8. SCHEDULE_FOLLOWUP
        elif intent == IntentType.SCHEDULE_FOLLOWUP:
            existing_lead = resolve_existing_lead(target_customer, target_lead_id)
            lead_id = existing_lead.lead_id if existing_lead else None
            phone = e.phone or (existing_lead.phone if existing_lead else "")
            cust_name = existing_lead.customer_name if existing_lead else target_customer

            scheduled_at = e.follow_up_at or "2026-11-29T11:00:00+05:30"
            notes = e.action_notes or transcript or f"Follow-up call with {cust_name}"

            new_fup = followup_service.create_followup(
                FollowupCreate(
                    lead_id=lead_id,
                    customer_name=cust_name,
                    phone=phone,
                    scheduled_at=scheduled_at,
                    notes=notes,
                    priority="high"
                ),
                user_id=user_id
            )

            date_disp = scheduled_at[:16].replace('T', ' at ')
            speech_msg = generate_localized_feedback(
                intent=intent,
                customer_name=cust_name,
                detected_language=det_lang,
                detected_code=det_code,
                details={"date_disp": date_disp}
            )

            activity_service.log_activity(
                intent="SCHEDULE_FOLLOWUP",
                action=f"Scheduled follow-up with {cust_name}",
                customer_name=cust_name,
                lead_id=lead_id,
                result="SUCCESS",
                transcript=transcript,
                user_id=user_id
            )

            active_ctx = {"customer_name": cust_name}
            if lead_id:
                active_ctx["lead_id"] = lead_id

            return VoiceExecuteResponse(
                success=True,
                intent=intent,
                action_performed=f"Scheduled follow-up for {cust_name} ({new_fup.followup_id})",
                speech_feedback=speech_msg,
                active_context=active_ctx,
                detected_language=det_lang,
                detected_language_code=det_code,
                data={"followup": new_fup.model_dump()}
            )

        # 8. UPDATE_LEAD_STATUS
        elif intent == IntentType.UPDATE_LEAD_STATUS:
            existing_lead = resolve_existing_lead(target_customer, target_lead_id)
            if not existing_lead:
                return VoiceExecuteResponse(
                    success=False,
                    intent=intent,
                    action_performed=f"Could not find lead matching '{target_customer}'",
                    speech_feedback=f"Sorry, I could not find an existing lead for {target_customer}. Please verify the name.",
                    detected_language=det_lang,
                    detected_language_code=det_code
                )

            new_status_str = (e.lead_status or "WARM").upper()
            try:
                status_enum = LeadStatus(new_status_str)
            except ValueError:
                status_enum = LeadStatus.WARM

            updated = lead_service.update_lead(existing_lead.lead_id, LeadUpdate(status=status_enum), user_id=user_id)
            speech_msg = f"Updated {existing_lead.customer_name}'s status to {status_enum.value}."

            activity_service.log_activity(
                intent="UPDATE_LEAD_STATUS",
                action=f"Changed status of {existing_lead.customer_name} to {status_enum.value}",
                customer_name=existing_lead.customer_name,
                lead_id=existing_lead.lead_id,
                result="SUCCESS",
                transcript=transcript,
                user_id=user_id
            )

            return VoiceExecuteResponse(
                success=True,
                intent=intent,
                action_performed=f"Updated status of {existing_lead.customer_name} to {status_enum.value}",
                speech_feedback=speech_msg,
                active_context={"customer_name": existing_lead.customer_name, "lead_id": existing_lead.lead_id},
                detected_language=det_lang,
                detected_language_code=det_code,
                data={"lead": updated.model_dump() if updated else {}}
            )

        # 9. UPDATE_LEAD
        elif intent == IntentType.UPDATE_LEAD:
            existing_lead = resolve_existing_lead(target_customer, target_lead_id)
            if not existing_lead:
                return VoiceExecuteResponse(
                    success=False,
                    intent=intent,
                    action_performed=f"Could not find lead for '{target_customer}'",
                    speech_feedback=f"Could not find an existing lead for {target_customer} to update.",
                    detected_language=det_lang,
                    detected_language_code=det_code
                )

            formatted_budget = e.budget_formatted or (format_budget_inr(e.budget_inr) if e.budget_inr else None)
            update_payload = LeadUpdate(
                property_type=e.property_type or existing_lead.property_type,
                configuration=e.configuration or existing_lead.configuration,
                location=e.location or existing_lead.location,
                budget_inr=e.budget_inr or existing_lead.budget_inr,
                budget_formatted=formatted_budget or existing_lead.budget_formatted,
                requirements=e.requirements or existing_lead.requirements
            )
            updated = lead_service.update_lead(existing_lead.lead_id, update_payload, user_id=user_id)
            changes = []
            if formatted_budget and formatted_budget != existing_lead.budget_formatted:
                changes.append(f"budget {formatted_budget}")
            if e.configuration and e.configuration != existing_lead.configuration:
                changes.append(f"configuration {e.configuration}")
            if e.location and e.location != existing_lead.location:
                changes.append(f"location {e.location}")
            if e.requirements and e.requirements != existing_lead.requirements:
                changes.append("requirements")
            changes_str = ", ".join(changes) if changes else "profile details"

            speech_msg = generate_localized_feedback(
                intent=intent,
                customer_name=existing_lead.customer_name,
                detected_language=det_lang,
                detected_code=det_code,
                details={"changes": changes_str}
            )

            activity_service.log_activity(
                intent="UPDATE_LEAD",
                action=f"Updated lead {existing_lead.customer_name} — {changes_str}",
                customer_name=existing_lead.customer_name,
                lead_id=existing_lead.lead_id,
                result="SUCCESS",
                transcript=transcript,
                user_id=user_id
            )

            return VoiceExecuteResponse(
                success=True,
                intent=intent,
                action_performed=f"Updated {existing_lead.customer_name}: {changes_str}",
                speech_feedback=speech_msg,
                active_context={"customer_name": existing_lead.customer_name, "lead_id": existing_lead.lead_id},
                detected_language=det_lang,
                detected_language_code=det_code,
                data={"lead": updated.model_dump() if updated else {}}
            )

        # 10. SEARCH_LEADS
        elif intent == IntentType.SEARCH_LEADS:
            search_term = target_customer if target_customer != "Client" else (e.location or transcript)
            results = lead_service.get_all_leads(user_id=user_id, search=search_term, limit=5)
            count = len(results)
            if count == 0:
                speech_msg = f"No leads found matching '{search_term}'."
            else:
                speech_msg = f"Found {count} lead{'s' if count > 1 else ''} matching '{search_term}'."

            return VoiceExecuteResponse(
                success=True,
                intent=intent,
                action_performed=f"Searched leads for '{search_term}'",
                speech_feedback=speech_msg,
                detected_language=det_lang,
                detected_language_code=det_code,
                data={"matches": [r.model_dump() for r in results]}
            )

        # Default fallback
        else:
            return VoiceExecuteResponse(
                success=True,
                intent=intent,
                action_performed="Captured voice note",
                speech_feedback=f"Voice note captured and logged for {target_customer}.",
                detected_language=det_lang,
                detected_language_code=det_code
            )

    except Exception as exc:
        logger.exception("Error executing voice action: %s", str(exc))
        return VoiceExecuteResponse(
            success=False,
            intent=intent,
            action_performed="Failed to execute voice command",
            speech_feedback="An error occurred while saving the information. Please try again.",
            error=str(exc),
            detected_language=det_lang,
            detected_language_code=det_code
        )


@router.get("/history", response_model=List[ActivityResponse])
def get_voice_history(
    limit: int = 20,
    current_user: Optional[Dict[str, Any]] = Depends(get_optional_user)
):
    """Returns recent voice processing activities scoped to user."""
    user_id = current_user["user_id"] if (current_user and isinstance(current_user, dict)) else "broker_1"
    return activity_service.get_activities(user_id=user_id, limit=limit)
