"""
test_system.py - End-to-End System & RBAC Verification Suite
Tests all endpoints, security rules, and workflows for SIH Support Desk.
"""

import os
import _cy_hook
import urllib.request
import urllib.error
import json
import threading
import time
import sys
from server import run

def http_req(url, method='GET', data=None, headers=None):
    if headers is None:
        headers = {}
    body = None
    if data is not None:
        body = json.dumps(data).encode('utf-8')
        headers['Content-Type'] = 'application/json'
    
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req) as response:
            status = response.status
            resp_headers = dict(response.headers)
            content = response.read()
            try:
                res_data = json.loads(content.decode('utf-8'))
            except Exception:
                try:
                    res_data = content.decode('utf-8')
                except Exception:
                    res_data = content
            return status, res_data, resp_headers
    except urllib.error.HTTPError as e:
        content = e.read()
        try:
            res_data = json.loads(content.decode('utf-8'))
        except Exception:
            res_data = content.decode('utf-8')
        return e.code, res_data, dict(e.headers)

def find_free_port():
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(('', 0))
        return s.getsockname()[1]

def run_tests(port=8000):
    base_url = f"http://127.0.0.1:{port}"
    print(f"\n--- Starting SIH Support Desk Verification Suite on port {port} ---")

    # 1. Health check
    status, res, _ = http_req(f"{base_url}/api/health")
    assert status == 200, f"Health check failed with {status}"
    assert res.get('status') == 'ok', "Health check returned unexpected payload"
    print("✅ 1. Health check passed:", res)

    # 2. Static files
    status, content, hdrs = http_req(f"{base_url}/index.html")
    assert status == 200 and "<!DOCTYPE html>" in content, "index.html serving failed"
    status, content, hdrs = http_req(f"{base_url}/report.html")
    assert status == 200 and "Report an Issue" in content, "report.html serving failed"
    status, content, hdrs = http_req(f"{base_url}/report")
    assert status == 200 and "Report an Issue" in content, "/report route failed"
    status, content, hdrs = http_req(f"{base_url}/admin.html")
    assert status == 200 and "Command Center" in content, "admin.html serving failed"
    status, content, hdrs = http_req(f"{base_url}/css/theme.css")
    assert status == 200 and "--teal-primary" in content, "theme.css serving failed"
    status, _, _ = http_req(f"{base_url}/favicon.ico")
    assert status == 200, f"Favicon endpoint failed with {status}"
    print("✅ 2. Static files (index.html, report.html, admin.html, theme.css, favicon.ico) served correctly")

    # 3. Public Ticket Submission
    test_dev_id = f"test-device-{int(time.time() * 1000)}"
    ticket_payload = {
        "teamName": "AutomatedTestTeam",
        "teamNo": "Table 99",
        "leaderName": "Alex Mercer",
        "category": "Hardware Components",
        "issue": "Verification test issue for GPIO pin inspection",
        "venue": "Hardware Lab 104 (Ground Floor)",
        "track": "hardware",
        "deviceId": test_dev_id
    }
    status, res, _ = http_req(f"{base_url}/api/tickets", method='POST', data=ticket_payload, headers={'X-Device-Id': test_dev_id})
    assert status == 201, f"Ticket submission failed with {status}: {res}"
    created_ticket = res['ticket']
    ticket_id = created_ticket['ticket_id']
    assert created_ticket.get('leader_name') == 'Alex Mercer', f"Leader name missing: {created_ticket}"
    print(f"✅ 3. Ticket submission passed: Created {ticket_id} (Leader: {created_ticket.get('leader_name')})")

    # 3b. Ticket Submission with Photo Attachment
    test_dev_id_photo = f"test-device-photo-{int(time.time() * 1000)}"
    fake_photo_data = "data:image/jpeg;base64,/9j/4AAQSkZJRgABAQEASABIAAD/2wBDAP"
    photo_ticket_payload = {
        "teamName": "ByteForce",
        "teamNo": "Table 2",
        "leaderName": "Priya Patel",
        "category": "Power & Electricity",
        "issue": "Damaged power strip with sparked socket",
        "venue": "Main Arena — Hall A",
        "photo": fake_photo_data,
        "deviceId": test_dev_id_photo
    }
    status, res, _ = http_req(f"{base_url}/api/tickets", method='POST', data=photo_ticket_payload, headers={'X-Device-Id': test_dev_id_photo})
    assert status == 201, f"Photo ticket submission failed: {res}"
    assert res['ticket'].get('photo') == fake_photo_data, "Photo not saved in ticket"
    print(f"✅ 3b. Photo attachment ticket submission passed: Created {res['ticket']['ticket_id']} with photo")

    # 4. Cooldown Rate Limiting
    status, res, _ = http_req(f"{base_url}/api/tickets", method='POST', data=ticket_payload, headers={'X-Device-Id': test_dev_id})
    assert status == 429, f"Expected 429 cooldown, got {status}"
    print(f"✅ 4. Cooldown enforcement passed: Rate limited second submission with status 429")

    # 5. Public Ticket Lookup
    status, res, _ = http_req(f"{base_url}/api/tickets/{ticket_id}")
    assert status == 200 and res['ticket']['ticket_id'] == ticket_id
    print(f"✅ 5. Public ticket retrieval passed for {ticket_id}")

    # 5b. Table Autofill Lookup Endpoint
    status, res, _ = http_req(f"{base_url}/api/teams/lookup?table=99")
    assert status == 200 and res.get('found'), f"Table lookup failed: {res}"
    assert "AutomatedTestTeam" in res['data']['team_name'], f"Expected AutomatedTestTeam, got {res}"
    assert res['data'].get('leader_name') == "Alex Mercer", f"Expected Alex Mercer, got {res}"
    print(f"✅ 5b. Table autofill lookup passed: Table 99 -> {res['data']['team_name']}, Leader: {res['data']['leader_name']} ({res['data']['venue']})")

    # 5c. Team Name Autofill Lookup Endpoint
    status, res, _ = http_req(f"{base_url}/api/teams/lookup?team=AutomatedTestTeam")
    assert status == 200 and res.get('found'), f"Team lookup failed: {res}"
    assert "99" in res['data']['team_no'], f"Expected Table 99, got {res}"
    assert res['data'].get('leader_name') == "Alex Mercer", f"Expected Alex Mercer, got {res}"
    print(f"✅ 5c. Team name autofill lookup passed: AutomatedTestTeam -> {res['data']['team_no']}, Leader: {res['data']['leader_name']} ({res['data']['venue']})")

    # 5d. Leader Name Autofill Lookup Endpoint
    status, res, _ = http_req(f"{base_url}/api/teams/lookup?leader=Alex%20Mercer")
    assert status == 200 and res.get('found'), f"Leader lookup failed: {res}"
    assert "AutomatedTestTeam" in res['data']['team_name'], f"Expected AutomatedTestTeam, got {res}"
    assert "99" in res['data']['team_no'], f"Expected Table 99, got {res}"
    print(f"✅ 5d. Leader autofill lookup passed: Alex Mercer -> Table 99 ({res['data']['team_name']})")

    # 6. Authentication - Invalid Key
    status, res, _ = http_req(f"{base_url}/api/auth/login", method='POST', data={"key": "INVALID-KEY-XYZ"})
    assert status == 401, f"Expected 401 for invalid key, got {status}"
    print("✅ 6. Invalid key authentication correctly rejected (401)")

    # 7. Authentication - Floor Volunteer Login
    status, res, _ = http_req(f"{base_url}/api/auth/login", method='POST', data={"key": "VOL-ALEX-2026"})
    assert status == 200 and res.get('success'), "Volunteer login failed"
    vol_token = res['token']
    assert res['user']['role'] == 'volunteer'
    print(f"✅ 7. Floor Volunteer login passed (Alex, Role: {res['user']['role']})")

    # 8. Volunteer Claim & Update Ticket
    status, res, _ = http_req(
        f"{base_url}/api/tickets/{ticket_id}",
        method='PATCH',
        data={"status": "Ongoing", "handledBy": "Floor Volunteer Alex", "remarks": "Alex dispatched with spare board."},
        headers={"Authorization": f"Bearer {vol_token}"}
    )
    assert status == 200 and res['ticket']['status'] == 'Ongoing'
    print(f"✅ 8. Volunteer 1-tap claim & status update passed: {ticket_id} is now Ongoing")

    # 9. RBAC Restriction Check - Volunteer cannot access Superadmin Roster
    status, res, _ = http_req(
        f"{base_url}/api/admin/users",
        method='GET',
        headers={"Authorization": f"Bearer {vol_token}"}
    )
    assert status == 403, f"Expected 403 Forbidden for volunteer accessing admin users, got {status}"
    print("✅ 9. RBAC restriction enforced: Volunteer blocked from Superadmin user management (403)")

    # 10. Authentication - Superadmin Login
    status, res, _ = http_req(f"{base_url}/api/auth/login", method='POST', data={"key": "SIH-OWNER-2026"})
    assert status == 200
    admin_token = res['token']
    assert res['user']['role'] == 'superadmin'
    print("✅ 10. Superadmin login passed (Lead Organizer, Role: superadmin)")

    # 11. Superadmin User Creation
    new_user_data = {
        "name": "Mentor Ada",
        "role": "mentor",
        "department": "AI & Algorithm Lab"
    }
    status, res, _ = http_req(
        f"{base_url}/api/admin/users",
        method='POST',
        data=new_user_data,
        headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert status == 201 and res.get('generated_key'), "Superadmin user creation failed"
    ada_key = res['generated_key']
    ada_id = res['user']['id']
    print(f"✅ 11. Superadmin created new Mentor (Ada, Key: {ada_key})")

    # 12. Mentor Login with Generated Key
    status, res, _ = http_req(f"{base_url}/api/auth/login", method='POST', data={"key": ada_key})
    assert status == 200 and res['user']['role'] == 'mentor'
    mentor_token = res['token']
    print("✅ 12. Newly created Mentor successfully authenticated with generated key")

    # 13. Mentor Resolves Ticket
    status, res, _ = http_req(
        f"{base_url}/api/tickets/{ticket_id}",
        method='PATCH',
        data={"status": "Solved", "handledBy": "Mentor Ada", "remarks": "Spare ESP32 module tested and handed over to table."},
        headers={"Authorization": f"Bearer {mentor_token}"}
    )
    assert status == 200 and res['ticket']['status'] == 'Solved'
    print(f"✅ 13. Mentor marked ticket {ticket_id} as Solved with resolution remarks")

    # 14. Superadmin CSV Export
    status, res, hdrs = http_req(
        f"{base_url}/api/export",
        method='GET',
        headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert status == 200 and "Ticket ID" in res and ticket_id in res
    print("✅ 14. CSV export verified: Data downloaded with proper CSV headers")

    # 15. Audit Trail Verification
    status, res, _ = http_req(
        f"{base_url}/api/admin/audit",
        method='GET',
        headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert status == 200 and len(res.get('logs', [])) > 0
    print(f"✅ 15. Audit trail verified: {len(res['logs'])} audit actions recorded")

    # 16. SLA Resolution Metrics Analytics
    status, res, _ = http_req(f"{base_url}/api/analytics/sla")
    assert status == 200, f"SLA Analytics failed: {res}"
    assert "avg_response_minutes" in res and "sla_compliance_pct" in res
    print(f"✅ 16. SLA Metrics verified: Avg Response={res['avg_response_minutes']}m, Compliance={res['sla_compliance_pct']}%")

    # 17. Problem Density Heatmap
    status, res, _ = http_req(f"{base_url}/api/analytics/heatmap")
    assert status == 200 and "venues" in res
    assert len(res['venues']) > 0
    print(f"✅ 17. Problem Heatmap verified: {len(res['venues'])} venues tracked")

    # 18. Native Excel (.xlsx) Export
    status, res, hdrs = http_req(
        f"{base_url}/api/analytics/export/excel",
        method='GET',
        headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert status == 200, f"Excel export failed with {status}"
    ct = next((v for k, v in hdrs.items() if k.lower() == 'content-type'), '')
    assert "spreadsheetml" in ct or "octet-stream" in ct or len(res) > 100
    print(f"✅ 18. Excel (.xlsx) export verified with proper content type")

    # 19. OpenAPI 3.0 Interactive Docs (/docs & /redoc)
    status, res, _ = http_req(f"{base_url}/docs")
    assert status == 200 and "SwaggerUIBundle" in str(res)
    status, res, _ = http_req(f"{base_url}/redoc")
    assert status == 200 and "redoc" in str(res).lower()
    print("✅ 19. OpenAPI 3.0 Documentation verified at /docs and /redoc")

    # 20. Live Broadcast Announcement Lifecycle
    status, res, _ = http_req(
        f"{base_url}/api/announcements",
        method='POST',
        data={"message": "Mentoring Round 2 starts in 15 minutes across all halls", "priority": "urgent"},
        headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert status == 201 and res.get('success'), f"Create announcement failed: {res}"
    ann_id = res['announcement']['id']

    status, res, _ = http_req(f"{base_url}/api/announcements")
    assert status == 200 and len(res.get('announcements', [])) > 0
    print("✅ 20. Live Broadcast Announcements verified: Active announcement published")

    status, res, _ = http_req(
        f"{base_url}/api/announcements/{ann_id}",
        method='DELETE',
        headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert status == 200 and res.get('success'), f"Delete announcement failed: {res}"

    # 21. Hardware Lab 104 Inventory
    status, res, _ = http_req(f"{base_url}/api/inventory")
    assert status == 200 and len(res.get('inventory', [])) >= 6
    print(f"✅ 21. Hardware Lab 104 Inventory verified: {len(res['inventory'])} component types tracked")

    status, res, _ = http_req(
        f"{base_url}/api/inventory/ESP32-WROOM",
        method='PATCH',
        data={"available_qty": 17},
        headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert status == 200 and res.get('success') and res['item']['available_qty'] == 17
    print("✅ 21b. Hardware Lab 104 Inventory update verified")

    # 22. Streamlined Ticket Creation (Only Table No, Category, and Issue required)
    streamlined_dev = f"streamlined-dev-{int(time.time() * 1000)}"
    status, res, _ = http_req(
        f"{base_url}/api/tickets",
        method='POST',
        data={
            "teamNo": "42",
            "category": "Power Socket / Extension Box",
            "issue": "Spike guard sparking under table 42",
            "deviceId": streamlined_dev
        }
    )
    t_id = res.get('ticket_id') or (res.get('ticket') and res['ticket'].get('ticket_id'))
    assert status == 201 and t_id, f"Streamlined ticket failed: {res}"
    print(f"✅ 22. Streamlined ticket submission without mandatory team name passed: Created {t_id}")

    print("\n🎉 ALL 22 VERIFICATION TESTS PASSED SUCCESSFULLY! 🎉\n")

if __name__ == '__main__':
    port = find_free_port()
    t = threading.Thread(target=run, kwargs={'port': port}, daemon=True)
    t.start()
    for _ in range(30):
        time.sleep(0.25)
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=0.5) as r:
                if r.status == 200:
                    break
        except Exception:
            pass
    try:
        run_tests(port)
    except Exception as e:
        print("❌ Test failed:", e)
        sys.exit(1)
