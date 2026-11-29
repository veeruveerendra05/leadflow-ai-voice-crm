import pytest
from fastapi.testclient import TestClient

from main import app
from database import seed_demo_records_if_empty

client = TestClient(app)


def test_root():
    resp = client.get("/")
    assert resp.status_code == 200
    data = resp.json()
    assert "LeadFlow AI Backend" in data["message"]


def test_health():
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert "database" in data


def test_unauthenticated_endpoints_rejected():
    # Attempting to access protected endpoints without JWT token must return 401
    resp = client.get("/api/leads")
    assert resp.status_code == 401
    assert "detail" in resp.json()

    resp = client.get("/api/followups")
    assert resp.status_code == 401

    resp = client.get("/api/analytics")
    assert resp.status_code == 401

    resp = client.get("/api/activities")
    assert resp.status_code == 401


def test_auth_registration_and_login():
    # Register a new broker
    import uuid
    uid = uuid.uuid4().hex[:8]
    reg_payload = {
        "email": f"test_broker_{uid}@leadflow.ai",
        "password": "SecurePassword123!",
        "full_name": "Test Broker",
        "agency_name": "Apex Realty Hyderabad"
    }
    reg_resp = client.post("/api/auth/register", json=reg_payload)
    assert reg_resp.status_code == 201
    reg_data = reg_resp.json()
    assert "access_token" in reg_data
    assert reg_data["user"]["email"] == reg_payload["email"]
    assert reg_data["user"]["agency_name"] == "Apex Realty Hyderabad"

    # Login with same credentials
    login_payload = {
        "email": reg_payload["email"],
        "password": reg_payload["password"]
    }
    login_resp = client.post("/api/auth/login", json=login_payload)
    assert login_resp.status_code == 200
    login_data = login_resp.json()
    assert "access_token" in login_data
    token = login_data["access_token"]

    # Verify /api/auth/me
    headers = {"Authorization": f"Bearer {token}"}
    me_resp = client.get("/api/auth/me", headers=headers)
    assert me_resp.status_code == 200
    me_data = me_resp.json()
    assert me_data["email"] == reg_payload["email"]


def test_multi_tenant_isolation():
    import uuid
    # Create User A
    uid_a = uuid.uuid4().hex[:8]
    resp_a = client.post("/api/auth/register", json={
        "email": f"broker_a_{uid_a}@leadflow.ai",
        "password": "PasswordA123!",
        "full_name": "Broker Alpha"
    })
    assert resp_a.status_code == 201
    token_a = resp_a.json()["access_token"]
    headers_a = {"Authorization": f"Bearer {token_a}"}

    # Create User B
    uid_b = uuid.uuid4().hex[:8]
    resp_b = client.post("/api/auth/register", json={
        "email": f"broker_b_{uid_b}@leadflow.ai",
        "password": "PasswordB123!",
        "full_name": "Broker Beta"
    })
    assert resp_b.status_code == 201
    token_b = resp_b.json()["access_token"]
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # User A creates a lead
    lead_payload_a = {
        "customer_name": f"Private Client of A {uid_a}",
        "phone": "+91 91111 22222",
        "property_type": "Apartment",
        "configuration": "3 BHK",
        "location": "Jubilee Hills",
        "budget_inr": 25000000,
        "status": "HOT"
    }
    create_resp = client.post("/api/leads", json=lead_payload_a, headers=headers_a)
    assert create_resp.status_code == 201
    lead_id_a = create_resp.json()["lead_id"]

    # User A verifies their lead exists
    leads_a = client.get("/api/leads", headers=headers_a).json()
    assert any(l["lead_id"] == lead_id_a for l in leads_a)

    # User B requests leads: MUST NOT see User A's lead
    leads_b = client.get("/api/leads", headers=headers_b).json()
    assert not any(l["lead_id"] == lead_id_a for l in leads_b)

    # User B attempts to access User A's lead directly by ID: MUST return 404
    get_b = client.get(f"/api/leads/{lead_id_a}", headers=headers_b)
    assert get_b.status_code == 404

    # User B attempts to delete User A's lead: MUST return 404
    del_b = client.delete(f"/api/leads/{lead_id_a}", headers=headers_b)
    assert del_b.status_code == 404

    # User A can safely delete their own lead
    del_a = client.delete(f"/api/leads/{lead_id_a}", headers=headers_a)
    assert del_a.status_code == 200


def test_authenticated_lead_and_followup_crud():
    import uuid
    uid = uuid.uuid4().hex[:8]
    reg_resp = client.post("/api/auth/register", json={
        "email": f"crud_broker_{uid}@leadflow.ai",
        "password": "CrudPassword123!",
        "full_name": "CRUD Broker"
    })
    token = reg_resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Clean initial state for new user
    init_leads = client.get("/api/leads", headers=headers).json()
    assert len(init_leads) == 0

    init_analytics = client.get("/api/analytics", headers=headers).json()
    assert init_analytics["total_leads"] == 0
    assert init_analytics["today_tasks"] == []

    # Create lead
    payload = {
        "customer_name": "Test Prospect Garu",
        "phone": "+91 99999 11111",
        "property_type": "Apartment",
        "configuration": "2 BHK",
        "location": "Guntur",
        "budget_inr": 4500000,
        "requirements": "East-facing 2BHK flat near bus stand",
        "status": "HOT"
    }
    create_resp = client.post("/api/leads", json=payload, headers=headers)
    assert create_resp.status_code == 201
    created = create_resp.json()
    lead_id = created["lead_id"]
    assert created["customer_name"] == "Test Prospect Garu"
    assert "₹45 Lakhs" in created["budget_formatted"]

    # Verify created lead in list and by ID
    get_resp = client.get(f"/api/leads/{lead_id}", headers=headers)
    assert get_resp.status_code == 200
    assert get_resp.json()["lead_id"] == lead_id

    # Update status
    update_resp = client.put(f"/api/leads/{lead_id}", json={"status": "WARM"}, headers=headers)
    assert update_resp.status_code == 200
    assert update_resp.json()["status"] == "WARM"

    # Create follow-up
    fup_payload = {
        "customer_name": "Test Prospect Garu",
        "phone": "+91 99999 11111",
        "scheduled_at": "2026-11-29T16:00:00+05:30",
        "notes": "Follow up for site visit confirmation",
        "priority": "high",
        "lead_id": lead_id
    }
    fup_resp = client.post("/api/followups", json=fup_payload, headers=headers)
    assert fup_resp.status_code == 201
    fup_id = fup_resp.json()["followup_id"]

    # Mark complete
    patch_resp = client.patch(f"/api/followups/{fup_id}/complete", headers=headers)
    assert patch_resp.status_code == 200
    assert patch_resp.json()["status"] == "COMPLETED"

    # Verify analytics reflects the lead
    analytics_resp = client.get("/api/analytics", headers=headers)
    assert analytics_resp.status_code == 200
    assert analytics_resp.json()["total_leads"] == 1

    # Activities logged
    act_resp = client.get("/api/activities", headers=headers)
    assert act_resp.status_code == 200
    assert len(act_resp.json()) >= 2

    # Cleanup
    assert client.delete(f"/api/followups/{fup_id}", headers=headers).status_code == 200
    assert client.delete(f"/api/leads/{lead_id}", headers=headers).status_code == 200


def test_authenticated_notes_crud_and_isolation():
    """Verify Notes CRUD operations, search, and multi-tenant isolation."""
    import uuid
    uid_a = uuid.uuid4().hex[:6]
    uid_b = uuid.uuid4().hex[:6]

    res_a = client.post("/api/auth/register", json={
        "email": f"notes_a_{uid_a}@leadflow.ai",
        "password": "Password123!",
        "full_name": "Broker Note A"
    })
    token_a = res_a.json()["access_token"]
    headers_a = {"Authorization": f"Bearer {token_a}"}

    res_b = client.post("/api/auth/register", json={
        "email": f"notes_b_{uid_b}@leadflow.ai",
        "password": "Password123!",
        "full_name": "Broker Note B"
    })
    token_b = res_b.json()["access_token"]
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # User A creates a note
    create_payload = {
        "title": "Ramesh — Additional Property Requirements",
        "original_transcript": "Ramesh prefers the second floor, an east-facing flat, car parking and a balcony.",
        "processed_content": "- Second-floor preference\n- East-facing flat\n- Car parking required\n- Balcony required",
        "customer_name": "Ramesh",
        "detected_language": "English"
    }
    create_resp = client.post("/api/notes", json=create_payload, headers=headers_a)
    assert create_resp.status_code == 201
    note_a = create_resp.json()
    note_id = note_a["note_id"]
    assert note_a["title"] == "Ramesh — Additional Property Requirements"
    assert note_a["customer_name"] == "Ramesh"

    # User A retrieves note by ID
    get_resp = client.get(f"/api/notes/{note_id}", headers=headers_a)
    assert get_resp.status_code == 200
    assert get_resp.json()["note_id"] == note_id

    # User A searches notes
    search_resp = client.get("/api/notes?search=balcony", headers=headers_a)
    assert search_resp.status_code == 200
    assert len(search_resp.json()) == 1

    # User B cannot see User A's note in list or by ID
    list_b = client.get("/api/notes", headers=headers_b).json()
    assert not any(n["note_id"] == note_id for n in list_b)

    get_b = client.get(f"/api/notes/{note_id}", headers=headers_b)
    assert get_b.status_code == 404

    # User A updates note
    update_resp = client.put(f"/api/notes/{note_id}", json={"title": "Ramesh — Updated Requirements"}, headers=headers_a)
    assert update_resp.status_code == 200
    assert update_resp.json()["title"] == "Ramesh — Updated Requirements"

    # User A deletes note
    del_resp = client.delete(f"/api/notes/{note_id}", headers=headers_a)
    assert del_resp.status_code == 200


def test_dashboard_followup_voice_completion_metrics():
    """
    Verification test for CHANGE 9:
    Initial state:
    Total Leads: 5, Total Follow-ups: 1, Completed Follow-ups: 0, Pending Follow-ups: 1
    After user says: 'Mark Ramesh's follow-up as done.'
    Expected state:
    Total Leads: 5, Total Follow-ups: 1, Completed Follow-ups: 1, Pending Follow-ups: 0
    Total number of follow-ups must not increase.
    Repeated completion must not double count.
    Lead status update ('Close Rajesh's deal.') must update lead status correctly.
    """
    import uuid
    uid = uuid.uuid4().hex[:6]
    res = client.post("/api/auth/register", json={
        "email": f"metrics_{uid}@leadflow.ai",
        "password": "Password123!",
        "full_name": "Metrics Broker"
    })
    token = res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Create 5 leads (one named Ramesh, one named Rajesh)
    names = ["Ramesh", "Rajesh", "Priya", "Suresh", "Amit"]
    leads = {}
    for name in names:
        create_res = client.post("/api/leads", json={
            "customer_name": name,
            "property_type": "Apartment",
            "configuration": "3 BHK",
            "location": "Madhapur",
            "budget_inr": 12000000,
            "status": "NEW"
        }, headers=headers)
        assert create_res.status_code == 201
        leads[name] = create_res.json()

    # 2. Create 1 follow-up for Ramesh (pending)
    fup_res = client.post("/api/followups", json={
        "customer_name": "Ramesh",
        "lead_id": leads["Ramesh"]["lead_id"],
        "scheduled_at": "2026-11-30T10:00:00+05:30",
        "notes": "Discuss 3BHK flat in Madhapur"
    }, headers=headers)
    assert fup_res.status_code == 201

    # 3. Verify initial dashboard metrics
    init_stats = client.get("/api/analytics", headers=headers).json()
    assert init_stats["total_leads"] == 5
    assert init_stats["total_followups"] == 1
    assert init_stats["completed_followups"] == 0
    assert init_stats["pending_followups"] == 1

    # 4. User says: 'Mark Ramesh's follow-up as done.'
    process_res = client.post("/api/voice/process", json={
        "transcript": "Mark Ramesh's follow-up as done."
    }, headers=headers)
    assert process_res.status_code == 200
    p_data = process_res.json()
    assert p_data["intent"] == "COMPLETE_FOLLOWUP"
    assert "Ramesh" in p_data["entities"]["customer_name"]

    # Execute voice action
    exec_res = client.post("/api/voice/execute", json={
        "intent": p_data["intent"],
        "entities": p_data["entities"],
        "confirmed": True,
        "transcript": "Mark Ramesh's follow-up as done."
    }, headers=headers)
    assert exec_res.status_code == 200
    assert exec_res.json()["success"] is True

    # 5. Verify updated dashboard metrics:
    # Total Leads: 5, Total Follow-ups: 1, Completed Follow-ups: 1, Pending Follow-ups: 0
    updated_stats = client.get("/api/analytics", headers=headers).json()
    assert updated_stats["total_leads"] == 5
    assert updated_stats["total_followups"] == 1, "Total follow-ups must not increase!"
    assert updated_stats["completed_followups"] == 1
    assert updated_stats["pending_followups"] == 0

    # 6. Test repeated completion commands to ensure completed task is not counted twice
    repeat_res = client.post("/api/voice/execute", json={
        "intent": "COMPLETE_FOLLOWUP",
        "entities": {"customer_name": "Ramesh"},
        "confirmed": True,
        "transcript": "Mark Ramesh's follow-up as done."
    }, headers=headers)
    assert repeat_res.status_code == 200
    # Metrics remain identical (not double-counted)
    stats_after_repeat = client.get("/api/analytics", headers=headers).json()
    assert stats_after_repeat["total_leads"] == 5
    assert stats_after_repeat["total_followups"] == 1
    assert stats_after_repeat["completed_followups"] == 1
    assert stats_after_repeat["pending_followups"] == 0

    # 7. Apply equivalent correctness to lead status updates: 'Close Rajesh's deal.'
    close_process = client.post("/api/voice/process", json={
        "transcript": "Close Rajesh's deal."
    }, headers=headers)
    assert close_process.status_code == 200
    assert close_process.json()["intent"] == "UPDATE_LEAD_STATUS"
    assert "Rajesh" in close_process.json()["entities"]["customer_name"]

    close_exec = client.post("/api/voice/execute", json={
        "intent": "UPDATE_LEAD_STATUS",
        "entities": close_process.json()["entities"],
        "confirmed": True,
        "transcript": "Close Rajesh's deal."
    }, headers=headers)
    assert close_exec.status_code == 200
    assert close_exec.json()["success"] is True

    # Verify Rajesh's status in DB changed to CLOSED_WON
    rajesh_lead = client.get(f"/api/leads/{leads['Rajesh']['lead_id']}", headers=headers).json()
    assert rajesh_lead["status"] == "CLOSED_WON"


def test_activity_deletion_and_isolation():
    """Verify authenticated user can delete/hide their activity, and User B cannot delete User A's activity."""
    import uuid
    uid_a = uuid.uuid4().hex[:6]
    uid_b = uuid.uuid4().hex[:6]

    res_a = client.post("/api/auth/register", json={
        "email": f"act_a_{uid_a}@leadflow.ai",
        "password": "Password123!",
        "full_name": "Activity User A"
    })
    token_a = res_a.json()["access_token"]
    headers_a = {"Authorization": f"Bearer {token_a}"}

    res_b = client.post("/api/auth/register", json={
        "email": f"act_b_{uid_b}@leadflow.ai",
        "password": "Password123!",
        "full_name": "Activity User B"
    })
    token_b = res_b.json()["access_token"]
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # User A creates a lead, which automatically generates an activity
    lead_res = client.post("/api/leads", json={
        "customer_name": "Ananya",
        "property_type": "Apartment",
        "configuration": "2 BHK",
        "location": "Visakhapatnam",
        "budget_inr": 6000000
    }, headers=headers_a)
    assert lead_res.status_code == 201

    # User A gets activities
    acts_a = client.get("/api/activities", headers=headers_a).json()
    assert len(acts_a) >= 1
    act_id = acts_a[0]["activity_id"]

    # User B cannot delete User A's activity
    del_b = client.delete(f"/api/activities/{act_id}", headers=headers_b)
    assert del_b.status_code == 404

    # User A deletes their activity
    del_a = client.delete(f"/api/activities/{act_id}", headers=headers_a)
    assert del_a.status_code == 200
    assert del_a.json()["success"] is True

    # Activity no longer appears in User A's list
    acts_after = client.get("/api/activities", headers=headers_a).json()
    assert not any(a["activity_id"] == act_id for a in acts_after)

    # Lead record remains completely intact
    lead_after = client.get(f"/api/leads/{lead_res.json()['lead_id']}", headers=headers_a)
    assert lead_after.status_code == 200
    assert lead_after.json()["customer_name"] == "Ananya"


