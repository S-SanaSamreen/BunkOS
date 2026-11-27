import requests, json, sys

url = "http://127.0.0.1:8000/api/v1/auth/login"
payload = {"email": "attendant@bunkos.demo", "password": "Password123!"}
headers = {"Content-Type": "application/json"}

try:
    resp = requests.post(url, json=payload, headers=headers, timeout=10)
    resp.raise_for_status()
    data = resp.json()
    print("Login success:")
    print(json.dumps(data, indent=2))
except Exception as e:
    print("Login failed:", e)
    sys.exit(1)
