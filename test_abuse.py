"""
Abuse simulation script — 3 scenarios that demonstrate each protection layer.

Run the server first:
    uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

Then run this script:
    python test_abuse.py

Each scenario prints a clear header, fires requests, and explains what you
should see. Press Enter between scenarios to continue.
"""

import time
import requests

BASE_URL = "http://localhost:8000/chat"

# A short message so each request is fast.
SHORT_MESSAGE = "What is a Python list?"


def chat(session_id: str, message: str = SHORT_MESSAGE, user_id: str = "test-user") -> requests.Response:
    return requests.post(
        BASE_URL + "/",
        json={"session_id": session_id, "message": message},
        headers={"X-User-ID": user_id},
        timeout=10,
    )


def print_response(n: int, resp: requests.Response) -> None:
    status = resp.status_code
    symbol = "✓" if status == 200 else "✗"
    try:
        body = resp.json()
        detail = body.get("reply", body.get("detail", body))
    except Exception:
        detail = resp.text[:120]
    print(f"  [{symbol}] Request {n:>2} → HTTP {status}  |  {str(detail)[:80]}")


# ======================================================================
# Scenario A: Rate limit
# Fire 15 requests in quick succession.
# Expected: first 10 succeed (HTTP 200), requests 11-15 get HTTP 429.
# ======================================================================
def scenario_a():
    print("\n" + "=" * 60)
    print("SCENARIO A: Bot flood — 15 requests from the same IP")
    print("Expected: requests 1-10 succeed, 11-15 get HTTP 429")
    print("=" * 60)

    for i in range(1, 16):
        resp = chat(session_id="scenario-a", user_id="bot-ip")
        print_response(i, resp)
        # tiny sleep so we don't overwhelm the test, but fast enough to trigger limit
        time.sleep(0.1)

    print("\n→ The rate limiter blocked the flood at request 11.")
    print("  In production, swap IP-based limiting for API-key-based for more accuracy.\n")


# ======================================================================
# Scenario B: Cost runaway — one user sending large messages
# We patch the daily limit to a tiny value (500 tokens) so you can
# trigger it without actually spending $$$. Edit DEFAULT_DAILY_LIMIT in
# cost_tracker.py for a real demo, or just watch the token counts climb.
# ======================================================================
def scenario_b():
    print("\n" + "=" * 60)
    print("SCENARIO B: Cost runaway — one user hitting the token budget")
    print("Expected: requests succeed until daily token limit is reached,")
    print("          then HTTP 429 with a clear budget message.")
    print("=" * 60)
    print("  Note: with DEFAULT_DAILY_LIMIT=50,000 this takes many requests.")
    print("  To see it quickly, temporarily set DEFAULT_DAILY_LIMIT=50 in")
    print("  app/services/cost_tracker.py and restart the server.\n")

    # Fire 8 requests and watch the token counter climb in server logs.
    for i in range(1, 9):
        resp = chat(
            session_id="scenario-b",
            message="Explain the entire Python data model in extreme detail, cover everything.",
            user_id="heavy-user",
        )
        print_response(i, resp)
        time.sleep(0.5)

    print("\n→ Check server logs for 'cost_recorded' and 'tokens_today' fields.")
    print("  Once 'tokens_today' crosses the limit, the next request gets 429.\n")


# ======================================================================
# Scenario C: Circuit breaker — simulate OpenAI failure
#
# HOW TO SEE IT:
#   1. In your .env, temporarily set OPENAI_API_KEY=fake-key-to-trigger-failure
#   2. Restart the server:  uvicorn app.main:app --reload
#   3. Run this scenario — watch the breaker trip after 5 failures
#   4. Restore your real key and restart.
# ======================================================================
def scenario_c():
    print("\n" + "=" * 60)
    print("SCENARIO C: Provider outage — circuit breaker")
    print("Expected: first 5 requests fail with HTTP 502 (OpenAI error),")
    print("          request 6+ get HTTP 503 (circuit is OPEN, blocked fast).")
    print("=" * 60)
    print("  To trigger this: set OPENAI_API_KEY=bad-key in .env and restart.\n")

    for i in range(1, 9):
        resp = chat(session_id="scenario-c", user_id="normal-user")
        print_response(i, resp)
        # No sleep — we want rapid failures to trip the breaker fast.
        time.sleep(0.2)

    print("\n→ Requests 1-5: HTTP 502 (OpenAI rejected the bad key).")
    print("  Requests 6-8: HTTP 503 (breaker is OPEN — no call made to OpenAI).")
    print("  After 60 seconds the breaker enters HALF_OPEN and tries one call.\n")


# ======================================================================
# Main
# ======================================================================
if __name__ == "__main__":
    print("\nProtection Layer Abuse Simulation")
    print("Make sure the server is running: uvicorn app.main:app --reload\n")

    input("Press Enter to run Scenario A (rate limit)...")
    scenario_a()

    input("Press Enter to run Scenario B (cost runaway)...")
    scenario_b()

    input("Press Enter to run Scenario C (circuit breaker)...")
    scenario_c()

    print("\nAll scenarios complete. Check your server terminal for structured JSON logs.")
