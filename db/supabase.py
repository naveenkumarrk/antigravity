import os
import logging
from datetime import datetime, timezone

logger = logging.getLogger("antigravity-db")

# Lazy import — supabase client only initialized when needed
_client = None


def _get_client():
    """Get or create Supabase client. Returns None if not configured."""
    global _client
    if _client is not None:
        return _client

    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_ANON_KEY")

    if not url or not key:
        logger.warning("Supabase not configured (SUPABASE_URL / SUPABASE_ANON_KEY missing). Logging disabled.")
        return None

    try:
        from supabase import create_client
        _client = create_client(url, key)
        logger.info("Supabase client initialized")
        return _client
    except ImportError:
        logger.warning("supabase package not installed. Run: pip install supabase")
        return None
    except Exception as e:
        logger.error(f"Failed to initialize Supabase: {e}")
        return None


async def check_usage_limit(client_id: str, monthly_limit: int) -> bool:
    """Check if client has exceeded monthly call limit. Returns True if within limit."""
    client = _get_client()
    if not client:
        return True  # Allow calls if DB not configured

    try:
        result = client.rpc("get_monthly_usage", {"p_client_id": client_id}).execute()
        if result.data and len(result.data) > 0:
            usage = result.data[0]
            call_count = usage.get("call_count", 0)
            if call_count >= monthly_limit:
                logger.warning(f"Client {client_id} exceeded monthly limit: {call_count}/{monthly_limit}")
                return False
            logger.info(f"Client {client_id} usage: {call_count}/{monthly_limit}")
        return True
    except Exception as e:
        logger.error(f"Usage check failed: {e}")
        return True  # Allow on error — don't block calls due to DB issues


async def log_call(
    client_id: str,
    caller_number: str,
    direction: str,
    started_at: str,
    duration_seconds: int,
    turn_count: int,
    total_llm_tokens: int,
    end_reason: str,
    language_detected: str = "unknown",
    transcript: list = None,
    booking_data: dict = None,
):
    """Log a completed call to Supabase."""
    client = _get_client()
    if not client:
        logger.info(f"Call log (no DB): {direction} call, {duration_seconds}s, {turn_count} turns, ended: {end_reason}")
        return

    ended_at = datetime.now(timezone.utc).isoformat()

    # Calculate cost (approximate)
    minutes = duration_seconds / 60
    cost_inr = round(minutes * 1.25, 2)  # ~₹1.25/min (Vobiz + Sarvam STT + TTS)

    call_data = {
        "client_id": client_id,
        "caller_number": caller_number or "unknown",
        "direction": direction,
        "started_at": started_at,
        "ended_at": ended_at,
        "duration_seconds": duration_seconds,
        "turn_count": turn_count,
        "total_llm_tokens": total_llm_tokens,
        "cost_inr": cost_inr,
        "end_reason": end_reason,
        "language_detected": language_detected,
        "transcript": transcript or [],
    }

    try:
        result = client.table("calls").insert(call_data).execute()
        call_id = result.data[0]["id"] if result.data else None
        logger.info(f"Call logged: {call_id} ({direction}, {duration_seconds}s, ₹{cost_inr})")

        # Save booking if captured
        if booking_data and call_id:
            booking_data["client_id"] = client_id
            booking_data["call_id"] = call_id
            client.table("bookings").insert(booking_data).execute()
            logger.info(f"Booking saved for call {call_id}")

    except Exception as e:
        logger.error(f"Failed to log call: {e}")


async def log_booking(client_id: str, call_id: str, booking_data: dict):
    """Save a booking captured during a call."""
    client = _get_client()
    if not client:
        logger.info(f"Booking (no DB): {booking_data}")
        return

    try:
        booking_data["client_id"] = client_id
        booking_data["call_id"] = call_id
        client.table("bookings").insert(booking_data).execute()
        logger.info(f"Booking saved: {booking_data.get('caller_name')} on {booking_data.get('preferred_date')}")
    except Exception as e:
        logger.error(f"Failed to save booking: {e}")
