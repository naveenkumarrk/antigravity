import os
import certifi

# Fix for macOS SSL Certificate errors — MUST be before other imports
os.environ["SSL_CERT_FILE"] = certifi.where()

import asyncio
import logging
import json
import time
from datetime import datetime, timezone
from dotenv import load_dotenv

from livekit import agents, api
from livekit.agents import AgentSession, Agent, RoomInputOptions
from livekit.plugins import (
    openai,
    cartesia,
    deepgram,
    silero,
    sarvam,
)
from livekit.agents import llm

import config
from tools import AgentTools
from db.supabase import check_usage_limit, log_call

load_dotenv(".env")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("antigravity")


# =============================================================================
#  Provider Builders
# =============================================================================

def _build_stt():
    """Build STT provider — Sarvam for Indian languages, Deepgram as fallback."""
    provider = os.getenv("STT_PROVIDER", config.STT_PROVIDER).lower()

    if provider == "sarvam":
        logger.info(f"Using Sarvam STT (model={config.STT_MODEL}, lang={config.STT_LANGUAGE})")
        return sarvam.STT(
            language=config.STT_LANGUAGE,
            model=config.STT_MODEL,
            mode=config.STT_MODE,
        )

    # Fallback to Deepgram
    logger.info("Using Deepgram STT (fallback)")
    return deepgram.STT(model="nova-2", language="en")


def _build_tts(voice_override: str = None, language_override: str = None):
    """Build TTS provider — Sarvam for Indian voices, with fallback options."""
    provider = os.getenv("TTS_PROVIDER", config.DEFAULT_TTS_PROVIDER).lower()
    voice = voice_override or config.DEFAULT_TTS_VOICE
    language = language_override or config.SARVAM_LANGUAGE

    if provider == "sarvam":
        logger.info(f"Using Sarvam TTS (voice={voice}, lang={language}, model={config.SARVAM_MODEL})")
        return sarvam.TTS(
            model=config.SARVAM_MODEL,
            speaker=voice,
            target_language_code=language,
            speech_sample_rate=config.SARVAM_SAMPLE_RATE,
        )

    if provider == "cartesia":
        logger.info("Using Cartesia TTS")
        return cartesia.TTS(model=config.CARTESIA_MODEL, voice=config.CARTESIA_VOICE)

    if provider == "deepgram":
        logger.info("Using Deepgram TTS")
        return deepgram.TTS(model="aura-asteria-en")

    # Fallback to OpenAI
    logger.info("Using OpenAI TTS (fallback)")
    return openai.TTS(model="tts-1", voice="alloy")


def _build_llm(provider_override: str = None):
    """Build LLM — Groq (fast) or OpenAI (fallback)."""
    provider = (provider_override or os.getenv("LLM_PROVIDER", config.DEFAULT_LLM_PROVIDER)).lower()

    if provider == "groq":
        logger.info(f"Using Groq LLM (model={config.GROQ_MODEL})")
        return openai.LLM(
            base_url="https://api.groq.com/openai/v1",
            api_key=os.getenv("GROQ_API_KEY"),
            model=os.getenv("GROQ_MODEL", config.GROQ_MODEL),
            temperature=config.GROQ_TEMPERATURE,
        )

    logger.info(f"Using OpenAI LLM (model={config.DEFAULT_LLM_MODEL})")
    return openai.LLM(model=config.DEFAULT_LLM_MODEL)


# =============================================================================
#  Agent
# =============================================================================

class ReceptionistAgent(Agent):
    """ANTIGRAVITY AI Voice Receptionist — handles inbound and outbound calls."""

    def __init__(self, tools: list, system_prompt: str = None) -> None:
        super().__init__(
            instructions=system_prompt or config.SYSTEM_PROMPT,
            tools=tools,
        )


# =============================================================================
#  Entrypoint
# =============================================================================

async def entrypoint(ctx: agents.JobContext):
    """
    Main entrypoint for the agent.

    Handles both inbound and outbound calls:
    - Inbound: Caller dials +91 number → Vobiz → LiveKit → Agent answers
    - Outbound: make_call.py dispatches → Agent joins room → Dials number
    """
    logger.info(f"Agent connecting to room: {ctx.room.name}")

    # --- Parse metadata ---
    phone_number = None
    call_direction = "inbound"
    config_dict = {}

    # Check job metadata (outbound dispatch from make_call.py)
    try:
        if ctx.job.metadata:
            data = json.loads(ctx.job.metadata)
            phone_number = data.get("phone_number")
            config_dict = data
            if phone_number:
                call_direction = "outbound"
    except Exception:
        pass

    # Check room metadata (dashboard dispatch)
    try:
        if ctx.room.metadata:
            data = json.loads(ctx.room.metadata)
            if data.get("phone_number"):
                phone_number = data["phone_number"]
                call_direction = data.get("direction", "outbound")
            config_dict.update(data)
    except Exception:
        pass

    # --- Determine caller number for inbound ---
    if call_direction == "inbound" and not phone_number:
        for p in ctx.room.remote_participants.values():
            if p.identity.startswith("sip_"):
                phone_number = p.identity.replace("sip_", "")
                break

    logger.info(f"Call direction: {call_direction}, phone: {phone_number}")

    # --- Check usage limits ---
    client_id = config_dict.get("client_id", config.CLIENT_ID)
    within_limit = await check_usage_limit(client_id, config.MONTHLY_CALL_LIMIT)
    if not within_limit:
        logger.warning(f"Client {client_id} exceeded usage limit. Rejecting call.")
        # TODO: Play a pre-recorded "limit exceeded" message via TTS and hang up
        ctx.shutdown()
        return

    # --- Build tools ---
    fnc_ctx = AgentTools(ctx, phone_number, config.SIP_DOMAIN)

    # --- Build session with Sarvam STT + Groq LLM + Sarvam TTS ---
    session = AgentSession(
        vad=silero.VAD.load(),
        stt=_build_stt(),
        llm=_build_llm(config_dict.get("model_provider")),
        tts=_build_tts(
            voice_override=config_dict.get("voice_id"),
            language_override=config_dict.get("language"),
        ),
    )

    # --- Build agent ---
    system_prompt = config_dict.get("system_prompt") or config.SYSTEM_PROMPT
    agent = ReceptionistAgent(
        tools=list(fnc_ctx.function_tools.values()),
        system_prompt=system_prompt,
    )

    # --- Track call metrics ---
    call_start = time.time()
    started_at = datetime.now(timezone.utc).isoformat()
    turn_count = 0

    # --- Start session ---
    await session.start(
        room=ctx.room,
        agent=agent,
        room_input_options=RoomInputOptions(
            close_on_disconnect=True,
        ),
    )

    # --- Handle outbound: dial the number ---
    should_dial = False
    if phone_number and call_direction == "outbound":
        user_already_here = any(
            "sip_" in p.identity for p in ctx.room.remote_participants.values()
        )
        if not user_already_here:
            should_dial = True

    if should_dial:
        logger.info(f"Dialing outbound: {phone_number}")
        try:
            await ctx.api.sip.create_sip_participant(
                api.CreateSIPParticipantRequest(
                    room_name=ctx.room.name,
                    sip_trunk_id=config.SIP_TRUNK_ID,
                    sip_call_to=phone_number,
                    participant_identity=f"sip_{phone_number}",
                    wait_until_answered=True,
                )
            )
            logger.info("Outbound call answered!")
            await session.generate_reply(instructions=config.INITIAL_GREETING)
        except Exception as e:
            logger.error(f"Outbound call failed: {e}")
            await _log_and_shutdown(ctx, client_id, phone_number, call_direction, started_at, call_start, 0, "dial_failed", fnc_ctx)
            return
    else:
        # Inbound call or dashboard dispatch — greet the caller
        greeting = config.INBOUND_GREETING if call_direction == "inbound" else config.FALLBACK_GREETING
        await session.generate_reply(instructions=greeting)

    # --- Wait for call to end ---
    # LiveKit handles the session lifecycle via close_on_disconnect.
    # We monitor for duration limits and tool-requested endings.
    end_reason = "caller_hangup"

    async def _monitor_call():
        nonlocal end_reason
        while True:
            await asyncio.sleep(1)
            elapsed = time.time() - call_start

            # Duration limit
            if elapsed >= config.MAX_CALL_DURATION_SECONDS:
                logger.info("Call duration limit reached")
                await session.generate_reply(instructions=config.CALL_END_PROMPT)
                end_reason = "duration_limit"
                await asyncio.sleep(5)
                break

            # Tool requested call end
            if fnc_ctx.call_ended:
                end_reason = "agent_ended"
                await asyncio.sleep(3)
                break

    try:
        # Run monitor alongside the session — session ends when room disconnects
        monitor_task = asyncio.create_task(_monitor_call())

        # Wait for the room to close (participant disconnect triggers this)
        disconnect_future = asyncio.get_event_loop().create_future()

        @ctx.room.on("disconnected")
        def on_disconnect(*args):
            if not disconnect_future.done():
                disconnect_future.set_result(True)

        # Wait for either monitor to end OR room to disconnect
        done, pending = await asyncio.wait(
            [monitor_task, asyncio.ensure_future(disconnect_future)],
            return_when=asyncio.FIRST_COMPLETED,
        )
        for task in pending:
            task.cancel()

    except asyncio.CancelledError:
        end_reason = "cancelled"
    except Exception as e:
        logger.error(f"Call monitor error: {e}")
        end_reason = "error"

    # --- Log the call ---
    await _log_and_shutdown(ctx, client_id, phone_number, call_direction, started_at, call_start, turn_count, end_reason, fnc_ctx)


async def _log_and_shutdown(ctx, client_id, phone_number, direction, started_at, call_start, turn_count, end_reason, fnc_ctx):
    """Log call to Supabase and shut down."""
    duration = int(time.time() - call_start)
    await log_call(
        client_id=client_id,
        caller_number=phone_number or "unknown",
        direction=direction,
        started_at=started_at,
        duration_seconds=duration,
        turn_count=turn_count,
        total_llm_tokens=0,  # TODO: track from LLM responses
        end_reason=end_reason,
        booking_data=fnc_ctx.booking_data if fnc_ctx else None,
    )
    logger.info(f"Call ended: {direction}, {duration}s, reason={end_reason}")
    ctx.shutdown()


if __name__ == "__main__":
    agents.cli.run_app(
        agents.WorkerOptions(
            entrypoint_fnc=entrypoint,
            agent_name=config.AGENT_NAME,
        )
    )
