import pytest
import asyncio
from services.gemini_service import (
    process_voice_transcript,
    extract_with_deterministic_ai,
    normalize_budget,
    parse_spoken_datetime,
    format_budget_inr,
)
from schemas.schemas import IntentType, VoiceExecuteRequest, ExtractedEntities
from routes.voice import execute_voice_action


def test_budget_normalization():
    assert normalize_budget("budget is around 1.35 Cr") == 13500000
    assert normalize_budget("budget 45 lakhs for this flat") == 4500000
    assert normalize_budget("cost 90 Lakhs") == 9000000
    assert normalize_budget("2.2 crore villa plot") == 22000000
    assert format_budget_inr(13500000) == "₹1.35 Cr"
    assert format_budget_inr(4500000) == "₹45 Lakhs"


def test_date_parsing():
    dt_repu = parse_spoken_datetime("repu evening 5 ki follow up call cheyyali")
    assert dt_repu is not None
    assert "05:00 PM" in dt_repu or "17:00" in dt_repu

    dt_tomorrow = parse_spoken_datetime("schedule call back tomorrow 4 PM")
    assert dt_tomorrow is not None
    assert "04:00 PM" in dt_tomorrow or "16:00" in dt_tomorrow

    dt_sunday = parse_spoken_datetime("Sunday 10am ki site visit arrange cheyali")
    assert dt_sunday is not None
    assert "10:00 AM" in dt_sunday or "10:00" in dt_sunday


def test_scenario_1_tenglish_3bhk():
    transcript = "Ramesh Garu phone chesaaru, Madhapur lo 3BHK flat kavali, budget around 1.35 Cr, gated community preference, Sunday 10am ki site visit arrange cheyali."
    result = asyncio.run(process_voice_transcript(transcript, "tenglish"))

    assert result.intent == IntentType.CREATE_LEAD
    assert "Ramesh" in (result.entities.customer_name or "")
    assert "Madhapur" in (result.entities.location or "")
    assert result.entities.budget_inr == 13500000
    assert "1.35 Cr" in (result.entities.budget_formatted or "")
    assert result.entities.follow_up_at is not None
    assert result.clarification_needed is False


def test_scenario_2_hinglish_commercial():
    transcript = "Amit Sharma ji se baat hui, Benz Circle main road par commercial shop dekh rahe hain, ground floor 1500 sqft, budget 90 Lakhs, loan already approved hai."
    result = asyncio.run(process_voice_transcript(transcript, "hinglish"))

    assert result.intent == IntentType.CREATE_LEAD
    assert "Amit Sharma" in (result.entities.customer_name or "")
    assert "Benz Circle" in (result.entities.location or "")
    assert result.entities.budget_inr == 9000000
    assert "90 Lakhs" in (result.entities.budget_formatted or "")


def test_scenario_3_english_villa():
    transcript = "Client Lakshmi Reddy called regarding 300 square yards villa plot in Tellapur, budget 2.2 Crores, clear title required, schedule call back tomorrow 4 PM."
    result = asyncio.run(process_voice_transcript(transcript, "english"))

    assert result.intent == IntentType.CREATE_LEAD
    assert "Lakshmi Reddy" in (result.entities.customer_name or "")
    assert "Tellapur" in (result.entities.location or "")
    assert result.entities.budget_inr == 22000000
    assert "2.2 Cr" in (result.entities.budget_formatted or "")


def test_scenario_4_ambiguous_clarification():
    transcript = "Someone called wanting a flat, please note down."
    result = asyncio.run(process_voice_transcript(transcript, "english"))

    assert result.clarification_needed is True
    assert result.clarification_question is not None


def test_scenario_5_status_update():
    transcript = "Srinivas Rao garu site visit chusaru, property chaala nachindi, lead status HOT ga update cheyandi."
    result = asyncio.run(process_voice_transcript(transcript, "tenglish"))

    assert result.intent == IntentType.UPDATE_LEAD_STATUS
    assert "Srinivas Rao" in (result.entities.customer_name or "")


def test_scenario_6_voice_execute_lead_and_followup():
    exec_req = VoiceExecuteRequest(
        intent=IntentType.CREATE_LEAD,
        confirmed=True,
        transcript="Venkatesh Garu ki Guntur Ring Road lo commercial plot kavali, budget 1.1 Cr, repu call cheyyali",
        entities=ExtractedEntities(
            customer_name="Venkatesh Garu",
            property_type="Plot",
            configuration="Commercial Plot",
            location="Guntur Ring Road",
            budget_inr=11000000,
            budget_formatted="₹1.1 Cr",
            follow_up_at="2026-11-29T11:00:00+05:30",
            lead_status="HOT"
        )
    )

    resp = execute_voice_action(exec_req)
    assert resp.success is True
    assert "Venkatesh Garu" in resp.action_performed
    assert "Successfully saved lead" in resp.speech_feedback
    assert "1.1 Cr" in resp.speech_feedback


def test_scenario_7_missing_followup_time_asks_clarification():
    """
    Regression test for User Issue:
    'A command containing \"repu call cheyyali\" without a specified time was assigned 2:00 AM.
    Ask for the missing time instead of inventing one.'
    Also verifies parsing endpoint does NOT claim 'Created new lead' before the save operation.
    """
    transcript = "Ramesh Garu phone chesaaru, Tellapur lo villa plot kavali, budget 2.5 Cr, repu call cheyyali"
    result = asyncio.run(process_voice_transcript(transcript, "tenglish"))

    # Assert time was NOT hallucinated (2.5 Cr must not become 2:00 AM)
    assert result.entities.follow_up_at is None or "2:00" not in (result.entities.follow_up_at or "")
    
    # Assert missing time explicitly prompts for clarification in user's detected language
    assert result.clarification_needed is True
    assert result.clarification_question is not None
    assert any(w in result.clarification_question.lower() for w in ["time", "samaya", "epudu", "eppudu", "kab", "timing", "ghanta"])

    # Assert parsing does not falsely report creation prior to confirmation
    assert "Created new lead" not in result.speech_summary
    assert "Confirm to save" in result.speech_summary or "Ready" in result.speech_summary or "Parsed" in result.speech_summary


def test_scenario_8_explicit_followup_time_succeeds_without_time_clarification():
    """
    Verifies that when explicit time IS spoken ('repu evening 5 ki'), it correctly resolves to 5:00 PM
    without triggering time clarification.
    """
    transcript = "Ramesh Garu phone chesaaru, Tellapur lo villa plot kavali, budget 2.5 Cr, repu evening 5 ki call cheyyali"
    result = asyncio.run(process_voice_transcript(transcript, "tenglish"))

    assert result.entities.follow_up_at is not None
    assert "05:00 PM" in result.entities.follow_up_at or "5:00" in result.entities.follow_up_at or "17:00" in result.entities.follow_up_at
    assert result.clarification_needed is False


def test_user_example_1_add_new_lead_vijayawada():
    """Example 1: Add new lead (Telugu / English / Mixed)"""
    transcript = "Rahul Vijayawada lo 3 BHK flat chusthunnadu, budget around 80 lakhs, repu morning 10 AM ki call chesi matladali"
    result = asyncio.run(process_voice_transcript(transcript, "tenglish"))
    assert result.intent == IntentType.CREATE_LEAD
    assert "Rahul" in (result.entities.customer_name or "")
    assert "Vijayawada" in (result.entities.location or "")
    assert result.entities.budget_inr == 8000000
    assert "80 Lakhs" in (result.entities.budget_formatted or "")
    assert "3 BHK" in (result.entities.configuration or "")
    assert result.entities.follow_up_at is not None
    assert "10:00" in (result.entities.follow_up_at or "")


def test_user_example_2_complete_followup():
    """Example 2: Complete follow-up"""
    transcript = "Mark Rahul's follow-up as done"
    result = asyncio.run(process_voice_transcript(transcript, "english"))
    assert result.intent == IntentType.COMPLETE_FOLLOWUP
    assert "Rahul" in (result.entities.customer_name or "")


def test_user_example_3_update_requirements():
    """Example 3: Update requirements"""
    transcript = "Update Priya's budget to 90 lakhs and change requirement to 3 BHK flat in Guntur"
    result = asyncio.run(process_voice_transcript(transcript, "english"))
    assert result.intent == IntentType.UPDATE_LEAD
    assert "Priya" in (result.entities.customer_name or "")
    assert result.entities.budget_inr == 9000000
    assert "3 BHK" in (result.entities.configuration or "")
    assert "Guntur" in (result.entities.location or "")


def test_user_example_4_tenglish_gannavaram():
    """Example 4: Telugu-English voice input"""
    transcript = "Ramesh Gannavaram lo 2 BHK flat chusthunnadu, budget around 60 lakhs, Monday evening 5 PM ki call cheyali"
    result = asyncio.run(process_voice_transcript(transcript, "tenglish"))
    assert result.intent == IntentType.CREATE_LEAD
    assert "Ramesh" in (result.entities.customer_name or "")
    assert "Gannavaram" in (result.entities.location or "")
    assert result.entities.budget_inr == 6000000
    assert "2 BHK" in (result.entities.configuration or "")
    assert result.entities.follow_up_at is not None
    assert "05:00 PM" in (result.entities.follow_up_at or "") or "17:00" in (result.entities.follow_up_at or "")


def test_user_example_5_multiple_actions():
    """Example 5: Multiple actions in single command"""
    transcript = "Mark Suresh's follow-up as completed, add a note that he liked the property, and schedule another meeting on Friday at 4 PM."
    result = asyncio.run(process_voice_transcript(transcript, "english"))
    assert result.intent == IntentType.MULTIPLE_ACTIONS
    assert "Suresh" in (result.entities.customer_name or "")
    assert result.sub_actions is not None
    assert len(result.sub_actions) >= 2


def test_context_awareness_pronoun_resolution():
    """Context Awareness: Pronoun resolution using active conversational context"""
    transcript = "Change his budget to 85 lakhs"
    result = asyncio.run(process_voice_transcript(transcript, "english", context_customer_name="Rahul", context_lead_id="lead_123"))
    assert result.intent == IntentType.UPDATE_LEAD
    assert result.entities.customer_name == "Rahul"
    assert result.entities.budget_inr == 8500000


def test_language_detection_native_telugu():
    """Verify native Telugu script detection, name preservation, and English translation."""
    transcript = "రమేష్ గారికి గుంటూరులో 3BHK ఫ్లాట్ కావాలి, బడ్జెట్ 50 లక్షలు"
    result = asyncio.run(process_voice_transcript(transcript, "auto"))
    assert result.detected_language in ("Telugu", "Tenglish")
    assert result.detected_language_code == "te-IN"
    assert "Ramesh" in (result.entities.customer_name or "")
    assert "Guntur" in (result.entities.location or "")
    assert "3 BHK" in (result.entities.configuration or "")
    assert result.entities.property_type == "Apartment"
    assert result.entities.budget_inr == 5000000


def test_language_detection_native_hindi():
    """Verify native Hindi script detection, name preservation, and English translation."""
    transcript = "राहुल को हैदराबाद में 2BHK फ्लैट चाहिए, बजट 60 लाख"
    result = asyncio.run(process_voice_transcript(transcript, "auto"))
    assert result.detected_language in ("Hindi", "Hinglish")
    assert result.detected_language_code == "hi-IN"
    assert "Rahul" in (result.entities.customer_name or "")
    assert "Hyderabad" in (result.entities.location or "")
    assert "2 BHK" in (result.entities.configuration or "")
    assert result.entities.property_type == "Apartment"
    assert result.entities.budget_inr == 6000000


def test_language_detection_spanish():
    """Verify international language detection (Spanish), customer name preservation, and English entity output."""
    transcript = "Cliente Carlos busca apartamento en Madrid, presupuesto 300000 euros"
    result = asyncio.run(process_voice_transcript(transcript, "auto"))
    assert result.detected_language == "Spanish"
    assert result.detected_language_code == "es-ES"
    assert "Carlos" in (result.entities.customer_name or "")
    assert "Madrid" in (result.entities.location or "")
    assert result.entities.property_type == "Apartment"
    assert result.entities.budget_inr == 300000


def test_language_detection_tenglish_code_mixed():
    """Verify code-mixed Tenglish is detected with correct BCP-47 code."""
    transcript = "Ramesh Garu phone chesaaru, Madhapur lo 3BHK flat kavali, budget around 1.35 Cr"
    result = asyncio.run(process_voice_transcript(transcript, "auto"))
    assert result.detected_language in ("Tenglish", "Telugu")
    assert result.detected_language_code == "te-IN"
    assert "Ramesh" in (result.entities.customer_name or "")
    assert "Madhapur" in (result.entities.location or "")


def test_localized_voice_execution_feedback():
    """Verify voice execute returns feedback in the user's detected spoken language."""
    exec_req_te = VoiceExecuteRequest(
        intent=IntentType.CREATE_LEAD,
        confirmed=True,
        transcript="రమేష్ గారికి గుంటూరులో 3BHK ఫ్లాట్ కావాలి",
        detected_language="Telugu",
        detected_language_code="te-IN",
        entities=ExtractedEntities(
            customer_name="Ramesh",
            property_type="Apartment",
            configuration="3 BHK",
            location="Guntur",
            budget_inr=5000000,
            budget_formatted="₹50 Lakhs"
        )
    )
    resp_te = execute_voice_action(exec_req_te)
    assert resp_te.success is True
    assert "Successfully saved lead" in resp_te.speech_feedback
    assert "విజయవంతంగా" in resp_te.speech_feedback or "Ramesh" in resp_te.speech_feedback
    assert resp_te.detected_language == "Telugu"
    assert resp_te.detected_language_code == "te-IN"


def test_target_commands_complete_followups_and_close_deal():
    """Verify explicit target voice commands from user requirements."""
    # 1. 'Mark Ramesh's follow-up as done.'
    r1 = extract_with_deterministic_ai("Mark Ramesh's follow-up as done.")
    assert r1.intent == IntentType.COMPLETE_FOLLOWUP
    assert "Ramesh" in r1.entities.customer_name

    # 2. 'Complete Priya's pending meeting.'
    r2 = extract_with_deterministic_ai("Complete Priya's pending meeting.")
    assert r2.intent == IntentType.COMPLETE_FOLLOWUP
    assert "Priya" in r2.entities.customer_name

    # 3. 'I have finished today's follow-up with Suresh.'
    r3 = extract_with_deterministic_ai("I have finished today's follow-up with Suresh.")
    assert r3.intent == IntentType.COMPLETE_FOLLOWUP
    assert "Suresh" in r3.entities.customer_name

    # 4. 'Ramesh gari follow-up complete cheyyi.'
    r4 = extract_with_deterministic_ai("Ramesh gari follow-up complete cheyyi.")
    assert r4.intent == IntentType.COMPLETE_FOLLOWUP
    assert "Ramesh" in r4.entities.customer_name

    # 5. 'Mark Amit's follow-up as completed.'
    r5 = extract_with_deterministic_ai("Mark Amit's follow-up as completed.")
    assert r5.intent == IntentType.COMPLETE_FOLLOWUP
    assert "Amit" in r5.entities.customer_name

    # 6. 'Close Rajesh's deal.'
    r6 = extract_with_deterministic_ai("Close Rajesh's deal.")
    assert r6.intent == IntentType.UPDATE_LEAD_STATUS
    assert "Rajesh" in r6.entities.customer_name
    assert r6.entities.lead_status == "CLOSED_WON"

    # 7. 'Update Ramesh's budget to 90 lakhs.'
    r7 = extract_with_deterministic_ai("Update Ramesh's budget to 90 lakhs.")
    assert r7.intent == IntentType.UPDATE_LEAD
    assert "Ramesh" in r7.entities.customer_name
    assert r7.entities.budget_inr == 9000000

    # 8. 'Move Ramesh to Under Negotiation.'
    r8 = extract_with_deterministic_ai("Move Ramesh to Under Negotiation.")
    assert r8.intent == IntentType.UPDATE_LEAD_STATUS
    assert "Ramesh" in r8.entities.customer_name
    assert r8.entities.lead_status == "WARM"

    # 9. 'Show all pending follow-ups.'
    r9 = extract_with_deterministic_ai("Show all pending follow-ups.")
    assert r9.intent == IntentType.GET_FOLLOWUPS

    # 10. 'Reschedule Priya's meeting to tomorrow at 4 PM.'
    r10 = extract_with_deterministic_ai("Reschedule Priya's meeting to tomorrow at 4 PM.")
    assert r10.intent == IntentType.RESCHEDULE_FOLLOWUP
    assert "Priya" in r10.entities.customer_name
    assert r10.entities.follow_up_at is not None




