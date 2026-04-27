import requests
import os
import sys


def resolve_ping_url():
    raw_url = (
        os.environ.get("MIDDLEWARE_URL")
        or os.environ.get("BACKEND_BASE_URL")
        or "http://localhost:8080"
    ).rstrip("/")
    if raw_url.endswith("/api/ping"):
        return raw_url
    return f"{raw_url}/api/ping"


def ping_middleware():
    url = resolve_ping_url()
    print(f"Pinging {url}...")
    try:
        response = requests.get(url, timeout=10)
        if response.status_code == 200:
            print(f"Success: {response.json()}")
        else:
            print(f"Failed with status code: {response.status_code}")
    except Exception as e:
        print(f"Error pinging middleware: {e}")
        sys.exit(1)


if __name__ == "__main__":
    ping_middleware()
