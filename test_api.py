import json
import os
import sys

DB_PATH = "tool_cabinet.db"
if os.path.exists(DB_PATH):
    os.remove(DB_PATH)

from app import app

client = app.test_client()


def test(name, method, path, data=None, expected_status=200):
    print(f"\n=== {name} ===")
    if method == "GET":
        resp = client.get(path)
    elif method == "POST":
        resp = client.post(path, data=json.dumps(data), content_type="application/json")
    elif method == "DELETE":
        resp = client.delete(path)
    print(f"Status: {resp.status_code}")
    body = resp.get_json()
    print(f"Response: {json.dumps(body, ensure_ascii=False, indent=2)}")
    if resp.status_code != expected_status:
        print(f"  !!! Expected {expected_status}, got {resp.status_code}")
        sys.exit(1)
    return body


test("Health check", "GET", "/health")

c1 = test("Create clay - zisha", "POST", "/materials", {"type": "clay", "name": "紫砂泥"}, 201)
c2 = test("Create clay - qingci", "POST", "/materials", {"type": "clay", "name": "青瓷土"}, 201)
test("Duplicate clay - conflict", "POST", "/materials", {"type": "clay", "name": "紫砂泥"}, 409)
test("Invalid type", "POST", "/materials", {"type": "wood", "name": "pine"}, 400)
test("Empty name", "POST", "/materials", {"type": "clay", "name": "   "}, 400)

g1 = test("Create glaze - qing glaze", "POST", "/materials", {"type": "glaze", "name": "青釉"}, 201)
g2 = test("Create glaze - jiang glaze", "POST", "/materials", {"type": "glaze", "name": "酱釉"}, 201)

test("List all materials", "GET", "/materials")
test("List clays only", "GET", "/materials?type=clay")
test("List glazes only", "GET", "/materials?type=glaze")
test("Invalid type filter", "GET", "/materials?type=metal", expected_status=400)

test("Delete clay zisha", "DELETE", f"/materials/{c1['id']}")
test("Delete non-existent", "DELETE", "/materials/99999", expected_status=404)
test("List clays after delete", "GET", "/materials?type=clay")

test("Create batch with free-text materials", "POST", "/kiln-batches", {
    "batch_no": "KILN-001",
    "clay": "zisha + qingci mix",
    "glaze": "custom qing glaze recipe",
    "temperature": 1230.5,
    "firing_date": "2026-06-13",
    "status": "firing",
    "note": "first test firing"
}, 201)

test("Create minimal batch", "POST", "/kiln-batches", {
    "temperature": 1200
}, 201)

test("List batches", "GET", "/kiln-batches")
test("Get single batch", "GET", "/kiln-batches/1")
test("Get non-existent batch", "GET", "/kiln-batches/99999", expected_status=404)

print("\n=== ALL TESTS PASSED ===")
os.remove(DB_PATH)
