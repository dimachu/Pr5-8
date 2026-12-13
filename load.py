"""Нагрузка для скриншотов 12, 13, 17: запросы 201 и 404 к UserService и экскурсии с событиями RabbitMQ."""
import json, time, urllib.request, urllib.error

def call(method, url, body=None):
    req = urllib.request.Request(url, method=method, data=json.dumps(body).encode() if body else None,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read() or "null")
    except urllib.error.HTTPError as e:
        return e.code, None

run = int(time.time())
for i in range(1, 201):
    call("POST", "http://localhost:8001/users",
         {"email": f"u{run}_{i}@example.org", "name": f"User {i}", "password": "secretpass123"})
    call("GET", "http://localhost:8001/users/00000000-0000-0000-0000-000000000000")
    _, tour = call("POST", "http://localhost:8006/tours", {"applicant_name": "Посетитель", "preferred_at": "2027-01-10T12:00:00"})
    call("PATCH", f"http://localhost:8006/tours/{tour['id']}", {"action": "confirm"})
    time.sleep(0.5)
    if i % 20 == 0:
        print(f"{i}/200")
