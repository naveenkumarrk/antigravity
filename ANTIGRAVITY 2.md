# ANTIGRAVITY
### AI Voice Receptionist Platform — Complete Technical Specification

---

## What Is This

ANTIGRAVITY is a self-built AI voice receptionist platform designed for India-first, with global expansion capability. It replaces the need for prebuilt platforms like Vapi or Retell — which don't support Indian numbers, Indian languages, or Indian latency constraints.

At MVP, the goal is simple: **one working AI receptionist agent deployed for one paying client**, validated end-to-end on real phone calls.

---

## The Problem

- Vapi, Retell, Bland AI — none support +91 numbers natively (TRAI regulatory block)
- Twilio doesn't offer Indian numbers without complex workarounds
- US-built voice AI has ~1,400ms+ latency on Indian networks — unusable
- No existing platform handles Tamil-English, Hindi-English code-switching at production quality
- Indian SMBs (clinics, salons, coaching centres) lose revenue daily from missed calls
- A full-time receptionist costs ₹15,000-25,000/mo — AI receptionist can deliver same outcome at ₹3,999/mo

---

## MVP Goal

> Deploy one fully functional AI voice receptionist for one Indian business client. Validate real call quality, real latency, and willingness to pay.

**MVP is not a platform. It is a working service.**

No dashboard. No self-serve. No billing system. Just a phone number that answers calls intelligently — sounding as natural as Vapi, running on Indian infrastructure.

---

## Why Not Vapi?

Vapi's orchestration layer (endpointing, backchanneling, filler injection, noise filtering) is their core value prop and sounds incredible. But:

| Problem | Detail |
|---|---|
| **No +91 numbers** | TRAI requires SIP termination via Indian servers — Vapi doesn't support this |
| **Cost kills margins** | Vapi charges $0.05-0.15/min on top of providers. At 500 calls/mo, that's $150-450 vs our ~$12 |
| **Indian pricing unviable** | Client pays ₹3,999/mo (~$48). Vapi alone costs $60-160/mo = net loss |
| **No ownership** | You're reselling Vapi. They change pricing, you're dead |
| **Language quality** | Vapi uses Deepgram/ElevenLabs — decent but not Sarvam-level for Tanglish/code-switching |

**Our approach: replicate Vapi's natural conversation quality using LiveKit + Sarvam + Groq, at 10x lower cost, with native Indian number support.**

---

## How Vapi Sounds Natural (And How We Match It)

Vapi's voice quality comes from 7 specific techniques in their orchestration layer. Here's each one and exactly how we replicate it:

### 1. Streaming Architecture (Not Batch Processing)

**What Vapi does:** Processes audio in 20ms chunks instead of waiting for complete utterances. Three parallel streams: Audio Input → Transcription → Response Generation.

**How we match it:** LiveKit's VoicePipelineAgent does the same — streams audio through STT → LLM → TTS in real-time. No batch processing. Audio chunks flow continuously.

| | Vapi | ANTIGRAVITY (LiveKit) |
|---|---|---|
| Audio chunk size | 20ms | ~20ms (WebRTC native) |
| Processing | Parallel streams | VoicePipelineAgent parallel pipeline |
| Streaming STT | Yes (Deepgram/AssemblyAI) | Yes (Sarvam Saaras v3 WebSocket streaming) |
| Streaming LLM | Yes (token-by-token) | Yes (Groq streaming, 0.26s TTFT) |
| Streaming TTS | Yes (first-byte < 250ms) | Yes (Sarvam Bulbul v3 streaming, sub-250ms first byte) |

### 2. Intelligent Endpointing (Knowing When the User Is Done)

**What Vapi does:** Custom fusion audio-text model that combines tone analysis + transcript content to decide pause length before responding. Rule-based + ML-based prediction. Reduced premature interruptions by 73% vs fixed timeout.

**How we match it:** LiveKit's Turn Detector Model — a custom open-weights model that runs context-aware turn detection on top of VAD/STT data.

```python
# LiveKit turn detection configuration
session = AgentSession(
    turn_handling=TurnHandlingOptions(
        turn_detection="stt",                    # Use Sarvam's phrase endpoints
        min_endpointing_delay=0.07,              # 70ms — matches Sarvam's processing latency
    ),
    vad=silero.VAD.load(),                       # Silero VAD for speech boundary detection
)
```

**Tuning options:**
- `min_endpointing_delay` / `max_endpointing_delay` — how long to wait after silence
- Dynamic endpointing — adapts delays based on session pause statistics
- Can switch to LiveKit's MultilingualModel for context-aware detection

### 3. Greedy Inference (Predict and Scrap)

**What Vapi does:** When it thinks the user is done, immediately sends to LLM. If wrong (user keeps talking), cancels LLM request and restarts with full updated transcript.

**How we match it:** LiveKit does this natively — when VAD detects end-of-speech, it immediately sends to LLM. If the user continues, it cancels and restarts. This is built into the VoicePipelineAgent.

### 4. Barge-In / Interruption Handling

**What Vapi does:** Sub-100ms interruption sequence: VAD event → abort LLM → stop TTS → clear buffers. Uses word-level TTS timestamps to know exactly which words the user heard before interrupting, and truncates conversation history accordingly.

**How we match it:** LiveKit's Adaptive Interruption Handling:

```python
session = AgentSession(
    turn_handling=TurnHandlingOptions(
        interruption=InterruptionOptions(
            mode="adaptive",                     # Distinguishes real interruptions from backchannels
            min_duration=0.5,                    # Minimum speech duration to count as interruption
            min_words=1,                         # Minimum words before triggering
            resume_false_interruption=True,       # Resume speaking after false positive
            false_interruption_timeout=2.0,       # Wait 2s before resuming
        ),
    ),
)
```

**What happens on interruption:**
1. Agent stops speaking immediately
2. Conversation history truncated to only what user actually heard
3. New user audio processed through pipeline
4. Response generated based on updated context

### 5. Backchanneling (Not Interrupting on "uh-huh")

**What Vapi does:** Proprietary model that detects backchannel cues ("yeah", "okay", "uh-huh") and filters them out so the agent doesn't stop speaking. Also injects its own backchannel responses at appropriate moments.

**How we match it:** LiveKit's Adaptive Interruption Handling includes backchannel filtering:

- Short listener cues ("uh-huh", "okay", "right") are detected and filtered
- Agent continues speaking without unnecessary turn switches
- Incidental sounds and background noise don't trigger interruptions
- **Enabled by default** on LiveKit Cloud with adaptive mode

### 6. Filler Words & Natural Speech

**What Vapi does:** Injects "um", "so", "well" into responses. Adds hesitations and stutters. Uses audio caching for common phrases to reduce latency.

**How we match it — three techniques:**

**a) LLM Prompt Engineering:**
```
Speak naturally like a real receptionist on a phone call.
Use occasional fillers like "hmm", "so", "well" to sound human.
Keep responses under 2 sentences. Never sound scripted.
```

**b) Sarvam TTS Natural Voice Quality:**
Sarvam Bulbul v3 voices are sourced from professional Indian voice artists with natural prosody, emotional range, and proper Indian accent cadence. They don't sound robotic because they're modeled on real human speech patterns — not concatenative synthesis.

**c) TTS Warm-up (Reduce Cold Start):**
```python
# Pre-warm the TTS connection at call start
# First TTS response has higher latency due to connection setup
# Warm it during the greeting to hide this from the user
```

### 7. Background Noise Filtering

**What Vapi does:** Proprietary audio filtering model that focuses on primary speaker and blocks background TV, echoes, cross-talk, and cellular noise.

**How we match it:**

- **LiveKit noise cancellation** — built-in, reduces background noise for better STT accuracy
- **Sarvam STT VAD** — Sarvam's streaming API includes voice activity detection with customizable sensitivity
- **Silero VAD** — additional local VAD with adaptive thresholding (4-state machine: QUIET → STARTING → SPEAKING → STOPPING)

---

## Architecture

```
INBOUND CALL FLOW:

Caller dials +91 number
        │
        ▼
   Vobiz SIP Trunk
   (Indian DID, TRAI compliant)
        │
        ▼
   LiveKit Cloud Room
   (WebRTC, low-latency)
        │
        ▼
   AI Agent joins room
   (LiveKit Agents SDK — Python)
        │
   ┌────┴──────────────────────────────────────┐
   │           VoicePipelineAgent               │
   │                                            │
   │  ┌─────────┐  ┌─────────┐  ┌────────────┐│
   │  │Silero   │  │ Sarvam  │  │  Sarvam    ││
   │  │VAD      │  │ STT     │  │  TTS       ││
   │  │(speech  │→ │(Saaras  │  │ (Bulbul v3)││
   │  │boundary)│  │ v3)     │  │ 35+ voices ││
   │  └─────────┘  └────┬────┘  └─────▲──────┘│
   │                     │              │       │
   │                     ▼              │       │
   │               ┌──────────┐         │       │
   │               │ Groq LLM │─────────┘       │
   │               │(Llama3.3 │                 │
   │               │ 70B)     │                 │
   │               └──────────┘                 │
   │                                            │
   │  Turn Detection ← Adaptive Interruptions   │
   │  Backchanneling ← Noise Cancellation       │
   └────────────────────────────────────────────┘
        │
        ▼
   Audio back to caller via LiveKit → Vobiz → Phone Network
        │
        ▼
   On call end → Log to Supabase
   (duration, turns, tokens, transcript, cost, booking)


OUTBOUND CALL FLOW (Post-MVP):

Dashboard → LiveKit API dispatch
        │
        ▼
   LiveKit creates room + dials via Vobiz SIP
        │
        ▼
   Recipient picks up → Agent joins room
        │
        ▼
   Same pipeline as inbound
```

### How LiveKit + Vobiz Connect

**Inbound:**
```
Phone Network → Vobiz DID (+91) → Vobiz SIP Trunk → LiveKit SIP URI
→ LiveKit creates room → Dispatch rule triggers agent → Agent joins room
→ Bidirectional audio via WebRTC
```

**Outbound:**
```
Your API → LiveKit SIP Participant API → Vobiz SIP Trunk → Phone Network
→ Recipient answers → Joins LiveKit room → Agent already in room
→ Conversation begins
```

**SIP Trunk Configuration:**
```python
# One-time setup via LiveKit API
trunk = await lk.sip.create_sip_outbound_trunk(
    CreateSIPOutboundTrunkRequest(
        trunk=SIPOutboundTrunkInfo(
            name="Vobiz India",
            address="YOUR_DOMAIN.sip.vobiz.ai",
            auth_username="YOUR_VOBIZ_USERNAME",
            auth_password="YOUR_VOBIZ_PASSWORD",
            numbers=["+919876543210"]
        )
    )
)
```

---

## Voice Pipeline — Detailed Component Specs

### STT: Sarvam Saaras v3

| Spec | Detail |
|---|---|
| Model | `saaras:v3` (recommended) — replaces legacy saarika:v2.5 |
| Languages | 12: Hindi, Tamil, Telugu, Bengali, Gujarati, Kannada, Malayalam, Marathi, Punjabi, Odia, Assamese, English (Indian) |
| Code-mixing | Native — handles Tanglish, Hinglish, and mixed-language mid-sentence |
| Streaming | WebSocket API, real-time partial transcripts |
| Audio format | PCM 16-bit, 16kHz (recommended), also supports 8kHz |
| VAD | Built-in voice activity detection with configurable sensitivity |
| Modes | Transcribe, Translate (to English), Verbatim (with fillers), Translit (romanized), Codemix |
| Latency | Sub-200ms for streaming transcripts |
| Cost | ₹30/hour (~₹0.50/min, ~$0.006/min) |
| LiveKit plugin | `livekit-plugins-sarvam` — native integration |

```python
stt = sarvam.STT(
    language="unknown",          # Auto-detect language
    model="saaras:v3",
    mode="transcribe",           # or "codemix" for mixed language
    flush_signal=True,           # Required for proper turn detection
)
```

### LLM: Groq — Model Selection

#### Available Models on Groq (Production)

| Model | Speed | TTFT | Cost (in/out per 1M) | Context | Function Calling | Verdict |
|---|---|---|---|---|---|---|
| **`llama-3.3-70b-versatile`** | 280 T/s | ~260ms | $0.59 / $0.79 | 131K | Yes | **Primary — use this** |
| `llama-3.1-8b-instant` | 560 T/s | ~130ms | $0.05 / $0.08 | 131K | Weak | Fallback if latency matters more than quality |
| `openai/gpt-oss-20b` | 1000 T/s | ~100ms | $0.075 / $0.30 | 131K | Untested | Worth testing — fastest, cheap |
| `openai/gpt-oss-120b` | 500 T/s | ~200ms | $0.15 / $0.60 | 131K | Yes | Overkill — slower than 70B for marginal gain |

#### Why `llama-3.3-70b-versatile` (Recommended)

1. **Function calling works reliably** — needed for `save_booking`, `transfer_call`, `end_call` tools. The 8B model is unreliable at tool use.
2. **280 T/s is fast enough** — at `max_tokens=150` (2 sentences), full response in ~0.5s. With streaming, user hears first word at ~260ms.
3. **Multilingual reasoning** — handles "book me an appointment for next Thursday at 3" in Tamil-English mix. The 8B model struggles.
4. **Nearly free** — a 2-minute call uses ~3,000-4,000 tokens. At $0.59/$0.79 per 1M, that's **~₹0.25/call**.

| Calls/month | 70B cost | 8B cost | Difference |
|---|---|---|---|
| 500 | ₹125 (~$1.50) | ₹20 (~$0.25) | ₹105 — not worth saving |
| 5,000 | ₹1,250 (~$15) | ₹200 (~$2.50) | ₹1,050 |

**Don't downgrade to 8B to save ₹105/month. Voice quality depends on LLM response quality.**

#### Model to Watch: `openai/gpt-oss-20b`

New on Groq — 1000 T/s, very cheap. If it handles function calling and multilingual well, it could be the sweet spot. **Test during build, default to 70B.**

```python
# Primary
llm = openai.LLM.with_groq(
    model="llama-3.3-70b-versatile",
    temperature=0.7,
)

# Fallback (if latency is too high)
# llm = openai.LLM.with_groq(model="llama-3.1-8b-instant", temperature=0.7)
```

### TTS: Sarvam Bulbul v3

| Spec | Detail |
|---|---|
| Model | `bulbul:v3` |
| Languages | 11: Hindi, Tamil, Telugu, Bengali, Gujarati, Kannada, Malayalam, Marathi, Punjabi, Odia, English (Indian) |
| Voices | 35+ (23 male, 16 female) — professional voice artists, not synthetic |
| Named voices | Shubh (default), Priya, Aditya, Ritu, Kavya, Rohan, and more |
| Streaming | WebSocket API, sub-250ms first-byte latency |
| Audio formats | PCM, WAV, MP3, OPUS, FLAC, MULAW, ALAW |
| Sample rates | 8kHz, 16kHz, 22.05kHz, 24kHz (REST: up to 48kHz) |
| Controls | Pace (0.5x-2.0x), Temperature (0.01-1.0) |
| Max chars | 2,500 per request |
| Cost | ₹15/10K characters (~$0.18/10K chars) |
| LiveKit plugin | `livekit-plugins-sarvam` — native integration |

**Why Sarvam TTS sounds natural (not robotic):**
- Voices trained on professional Indian voice artists — real prosody, emotion, cadence
- Lowest character error rate across all Indian-language TTS systems globally
- Handles numerics, STEM terms, named entities, abbreviations, and code-mixing correctly
- Not concatenative synthesis — neural TTS with natural speech patterns

```python
tts = sarvam.TTS(
    target_language_code="ta-IN",    # Tamil (or "en-IN", "hi-IN", etc.)
    model="bulbul:v3",
    speaker="kavya",                  # Natural female Tamil voice
)
```

### VAD: Silero VAD

| Spec | Detail |
|---|---|
| Type | Local neural network — no API call |
| Latency | ~50ms |
| Purpose | Speech boundary detection — when user starts/stops talking |
| Integration | LiveKit plugin, runs alongside Sarvam STT's built-in VAD |

```python
vad = silero.VAD.load()
```

### Turn Detection & Conversation Flow

```python
# Complete natural conversation configuration
session = AgentSession(
    stt=sarvam.STT(language="unknown", model="saaras:v3", mode="transcribe", flush_signal=True),
    llm=openai.LLM.with_groq(model="llama-3.3-70b-versatile", temperature=0.7),
    tts=sarvam.TTS(target_language_code="en-IN", model="bulbul:v3", speaker="kavya"),
    vad=silero.VAD.load(),
    turn_handling=TurnHandlingOptions(
        turn_detection="stt",                        # Sarvam phrase endpoints
        min_endpointing_delay=0.07,                  # 70ms — Sarvam's processing latency
        interruption=InterruptionOptions(
            mode="adaptive",                         # Distinguishes interruptions from backchannels
            min_duration=0.5,                        # 500ms min speech to count as interruption
            min_words=1,                             # At least 1 word before interrupting
            resume_false_interruption=True,           # Resume after "uh-huh" false positives
            false_interruption_timeout=2.0,           # 2s timeout before resuming
        ),
    ),
)
```

---

## Latency Budget

### Target: p50 < 500ms, p95 < 800ms

| Step | Component | Latency | Notes |
|---|---|---|---|
| Speech boundary | Silero VAD | ~50ms | Local, no network |
| Speech-to-text | Sarvam Saaras v3 (streaming) | ~150-200ms | WebSocket streaming, partial results |
| LLM response | Groq Llama 3.3 70B | ~260ms TTFT | LPU inference, 3x faster than GPT-4o |
| Text-to-speech | Sarvam Bulbul v3 (streaming) | ~200-250ms first byte | WebSocket streaming |
| Network (LiveKit) | WebRTC | ~20-40ms | Mumbai region, low-latency WebRTC |
| **Total (first word)** | | **~500-600ms** | Perceived latency is lower due to streaming |

### Perceived Latency Optimization

The user hears the first word at ~500ms. While they're listening to the first sentence, the LLM is still generating the second sentence and TTS is converting it. So the conversation feels continuous with no gaps.

**Comparison:**
| Platform | Typical Latency | Notes |
|---|---|---|
| Vapi (optimized) | ~465ms | Their benchmark with AssemblyAI + Groq + Rime |
| ANTIGRAVITY (target) | ~500-600ms | Sarvam STT/TTS + Groq |
| Human conversation | 200-500ms | Natural pause between turns |
| Noticeable delay | >800ms | Starts feeling robotic |

### Latency Optimization Techniques

1. **Streaming everything** — STT, LLM, and TTS all stream. No waiting for complete outputs.
2. **Groq LPU** — 0.26s TTFT, 275 tokens/sec. The fastest LLM inference available.
3. **Sarvam streaming TTS** — Sub-250ms first byte. Audio starts playing immediately.
4. **LiveKit WebRTC** — Lower latency than WebSocket. Direct peer-to-peer where possible.
5. **Mumbai region** — Sarvam (India), Groq (closest region), LiveKit Cloud (configurable region).
6. **TTS warm-up** — Pre-warm TTS connection during call setup, hide cold start in greeting.
7. **Greedy inference** — Start LLM immediately on probable end-of-turn. Cancel and restart if wrong.
8. **Prompt optimization** — Keep system prompt under 200 tokens. Trim conversation history to last 10 turns.

---

## Tech Stack (Final)

| Layer | Technology | Why |
|---|---|---|
| **Telephony** | Vobiz | Native +91 DIDs, SIP trunking, TRAI compliant, AI-first |
| **Voice Infrastructure** | LiveKit Cloud | Handles rooms, WebRTC, turn detection, interruptions, backchanneling — free tier: 1,000 agent min/mo |
| **VAD** | Silero VAD | Local neural network, ~50ms, runs alongside Sarvam VAD |
| **STT** | Sarvam Saaras v3 | 12 Indian languages, code-mixing, streaming WebSocket, best Indic accuracy |
| **LLM** | Groq (Llama 3.3 70B Versatile) | 0.26s TTFT, 280 T/s, function calling, free tier covers MVP |
| **TTS** | Sarvam Bulbul v3 | 35+ natural voices, 11 languages, sub-250ms streaming, professional quality |
| **Agent Framework** | LiveKit Agents SDK (Python) | VoicePipelineAgent handles the hard parts — we write business logic |
| **Database** | Supabase (free tier) | Call logs, usage tracking, bookings, agent config |
| **Backend** | FastAPI (Python) | API for agent config, webhooks, usage queries |
| **Deploy** | Railway / AWS Mumbai | Agent server close to Sarvam (India) and Vobiz (India) |

### What LiveKit Gives Us For Free

Without LiveKit, we'd spend 2 weeks building what it provides out of the box:

- Automatic VAD and turn-taking
- Adaptive interruption handling (distinguishes barge-in from "uh-huh")
- Backchannel filtering
- Audio streaming and room management
- SIP trunk integration (Vobiz plugs right in)
- Noise cancellation
- WebRTC transport (lower latency than WebSocket)
- Free US phone number (1 included)
- 1,000 agent minutes/month free

**We write: agent logic, system prompts, booking tools, usage tracking, and eventually the dashboard.**

---

## Language Support

| Language | STT (Sarvam) | TTS (Sarvam) | Code | Status |
|---|---|---|---|---|
| Tamil | Saaras v3 | Bulbul v3 | `ta-IN` | MVP |
| English (Indian) | Saaras v3 | Bulbul v3 | `en-IN` | MVP |
| Tamil-English (Tanglish) | Auto-detect / Codemix mode | Bulbul v3 | `unknown` | MVP |
| Hindi | Saaras v3 | Bulbul v3 | `hi-IN` | MVP |
| Hindi-English (Hinglish) | Auto-detect / Codemix mode | Bulbul v3 | `unknown` | MVP |
| Telugu | Saaras v3 | Bulbul v3 | `te-IN` | Post-MVP |
| Kannada | Saaras v3 | Bulbul v3 | `kn-IN` | Post-MVP |
| Bengali | Saaras v3 | Bulbul v3 | `bn-IN` | Post-MVP |
| Gujarati | Saaras v3 | Bulbul v3 | `gu-IN` | Post-MVP |
| Malayalam | Saaras v3 | Bulbul v3 | `ml-IN` | Post-MVP |
| Marathi | Saaras v3 | Bulbul v3 | `mr-IN` | Post-MVP |
| Punjabi | Saaras v3 | Bulbul v3 | `pa-IN` | Post-MVP |
| Odia | Saaras v3 | Bulbul v3 | `od-IN` | Post-MVP |

**Language detection:** Sarvam Saaras v3 auto-detects the spoken language when set to `language="unknown"`. The agent responds in the same language the caller uses.

---

## Agent Configuration

### MVP: Hardcoded per client

```python
AGENTS = {
    "smile-dental": {
        "business_name": "Smile Dental Clinic",
        "city": "Chennai",
        "phone": "+919876543210",
        "languages": ["ta-IN", "en-IN"],
        "voice": "kavya",                          # Sarvam voice ID
        "llm_model": "llama-3.3-70b-versatile",
        "system_prompt": """
You are a receptionist for Smile Dental Clinic in Chennai.
Callers will speak in Tamil, English, or a mix of both.
Always reply in the same language the caller uses.
Keep all replies under 2 sentences — this is a phone call, not a chat.
Speak naturally. Use occasional fillers like "hmm", "so", "well" to sound human.

You can:
- Book appointments (Mon-Sat, 9AM to 6PM)
- Tell callers about services (general dentistry, scaling, root canal, braces)
- Take a callback number if the doctor is unavailable
- Transfer to the doctor's personal number if urgent

You cannot:
- Give medical advice
- Confirm insurance
- Access patient records

If unsure, say: "I'll have our team call you back shortly."
If the caller wants to book, collect: name, preferred date/time, service needed.
        """,
        "business_hours": "Monday to Saturday, 9AM to 6PM",
        "fallback_message": "I'll make sure someone from our team calls you back.",
        "timeout_message": "Are you still there? Feel free to call back anytime.",
        "transfer_number": "+919876500000",
        "max_call_duration_seconds": 300,
        "max_turns_per_call": 20,
        "monthly_call_limit": 500,
        "monthly_minute_limit": 1500,
    }
}
```

### V2: Dashboard-configurable per client

All the above fields become editable in the dashboard UI. Client logs in, changes prompt, picks voice, sets hours.

---

## Usage Tracking & Rate Limiting

### Database Schema (Supabase)

```sql
-- Clients (one per business)
CREATE TABLE clients (
    id TEXT PRIMARY KEY,
    business_name TEXT NOT NULL,
    plan TEXT DEFAULT 'basic',
    monthly_call_limit INTEGER DEFAULT 500,
    monthly_minute_limit INTEGER DEFAULT 1500,
    max_call_duration_seconds INTEGER DEFAULT 300,
    max_turns_per_call INTEGER DEFAULT 20,
    active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT now()
);

-- Call logs (one per call)
CREATE TABLE calls (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    client_id TEXT REFERENCES clients(id),
    caller_number TEXT,
    direction TEXT DEFAULT 'inbound',           -- 'inbound' or 'outbound'
    started_at TIMESTAMPTZ,
    ended_at TIMESTAMPTZ,
    duration_seconds INTEGER,
    turn_count INTEGER,
    total_llm_tokens INTEGER,
    stt_seconds NUMERIC,
    tts_characters INTEGER,
    cost_inr NUMERIC,
    end_reason TEXT,                             -- 'caller_hangup', 'turn_limit', 'duration_limit', 'silence_timeout', 'error', 'transfer'
    language_detected TEXT,
    transcript JSONB,                            -- [{role, content, timestamp}]
    recording_url TEXT,
    created_at TIMESTAMPTZ DEFAULT now()
);

-- Bookings captured by AI
CREATE TABLE bookings (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    client_id TEXT REFERENCES clients(id),
    call_id UUID REFERENCES calls(id),
    caller_name TEXT,
    caller_phone TEXT,
    requested_date TEXT,
    requested_time TEXT,
    service TEXT,
    notes TEXT,
    status TEXT DEFAULT 'pending',               -- 'pending', 'confirmed', 'cancelled'
    created_at TIMESTAMPTZ DEFAULT now()
);

-- Monthly usage rollup
CREATE OR REPLACE FUNCTION get_monthly_usage(p_client_id TEXT)
RETURNS TABLE(call_count BIGINT, total_minutes NUMERIC) AS $$
    SELECT COUNT(*), COALESCE(SUM(duration_seconds) / 60.0, 0)
    FROM calls
    WHERE client_id = p_client_id
      AND started_at >= date_trunc('month', now());
$$ LANGUAGE sql;
```

### Where Checks Happen

| Check | Location | Action |
|---|---|---|
| Monthly call/minute quota | Agent `on_connect()` | Query Supabase, reject with fallback TTS if exceeded |
| Per-call duration cap | Agent turn handler | End call gracefully after N minutes |
| Per-call turn limit | Agent turn handler | End call gracefully after N turns |
| LLM token budget | LLM config | `max_tokens=150` + history trimmed to last 10 turns |
| Silence timeout | VAD + timer | Prompt "Are you still there?" after 10s, end after 15s |

---

## Call Session State

Each call gets isolated state through LiveKit's room-per-call model:

```python
class CallSession:
    client_id: str
    caller_number: str
    room_name: str
    conversation_history: list[dict]    # [{role, content}]
    turn_count: int = 0
    total_tokens: int = 0
    stt_seconds: float = 0
    tts_characters: int = 0
    started_at: float
    language_detected: str = "unknown"
    booking_intent: dict | None = None  # Captured by LLM function call
```

### Function Calling (Tools)

The LLM can call these functions during conversation:

```python
tools = [
    {
        "name": "save_booking",
        "description": "Save an appointment booking when the caller wants to schedule a visit",
        "parameters": {
            "caller_name": "string",
            "caller_phone": "string",
            "preferred_date": "string",
            "preferred_time": "string",
            "service": "string",
            "notes": "string"
        }
    },
    {
        "name": "transfer_call",
        "description": "Transfer the call to a human when the caller insists or the query is beyond AI capability",
        "parameters": {
            "reason": "string"
        }
    },
    {
        "name": "end_call",
        "description": "End the call politely when the conversation is complete",
        "parameters": {
            "summary": "string"
        }
    }
]
```

---

## File Structure

```
antigravity/
├── agent.py                     # LiveKit agent — VoicePipelineAgent + Sarvam + Groq
├── config.py                    # Agent configs per client + env vars
├── session.py                   # CallSession state management
├── tools.py                     # LLM function tools (save_booking, transfer, end_call)
├── db/
│   └── supabase.py              # Call logs, bookings, usage queries
├── setup/
│   ├── sip_trunk.py             # One-time Vobiz SIP trunk setup via LiveKit API
│   └── dispatch_rules.py        # One-time LiveKit dispatch rule setup
├── .env.example                 # Template (never commit .env)
├── requirements.txt
├── Dockerfile
└── README.md
```

### Core Agent Code (~50 lines)

```python
# agent.py
from livekit.agents import AgentSession, JobContext, WorkerOptions, cli
from livekit.agents.voice import Agent, TurnHandlingOptions, InterruptionOptions
from livekit.plugins import openai, sarvam, silero

class ReceptionistAgent(Agent):
    def __init__(self, client_config):
        super().__init__(
            instructions=client_config["system_prompt"],
            stt=sarvam.STT(
                language="unknown",
                model="saaras:v3",
                mode="transcribe",
                flush_signal=True,
            ),
            llm=openai.LLM.with_groq(
                model=client_config.get("llm_model", "llama-3.3-70b-versatile"),
                temperature=0.7,
            ),
            tts=sarvam.TTS(
                target_language_code=client_config["languages"][0],
                model="bulbul:v3",
                speaker=client_config.get("voice", "kavya"),
            ),
            vad=silero.VAD.load(),
            turn_handling=TurnHandlingOptions(
                turn_detection="stt",
                min_endpointing_delay=0.07,
                interruption=InterruptionOptions(
                    mode="adaptive",
                    min_duration=0.5,
                    min_words=1,
                    resume_false_interruption=True,
                    false_interruption_timeout=2.0,
                ),
            ),
        )
```

---

## Cost Analysis

### Per-Call Cost

| Component | Provider | Cost per minute |
|---|---|---|
| Telephony | Vobiz | ~₹0.50/min (estimated, confirm with Vobiz) |
| STT | Sarvam Saaras v3 | ₹0.50/min ($0.006/min) |
| LLM | Groq Llama 3.3 70B | ~₹0.25/call ($0.003/call — negligible) |
| TTS | Sarvam Bulbul v3 | ~₹0.25/min (~₹15/10K chars, avg 150 chars/min) |
| Voice infra | LiveKit (free tier, 1000 min/mo) | ₹0.00 |
| Agent session | LiveKit (free tier) | ₹0.00 |
| **Total per minute** | | **~₹1.25/min** |
| **Total per call (avg 2 min)** | | **~₹2.50/call** |

### Monthly P&L (First Client — 500 calls/mo)

| Item | Amount |
|---|---|
| Client pays | ₹3,999/mo |
| Vobiz (DID + minutes) | ~₹750 |
| Sarvam (STT + TTS) | ~₹625 |
| Groq LLM (70B) | ~₹125 (negligible) |
| LiveKit | ₹0 (free tier, 1000 min covers 500 calls) |
| Railway/server | ₹0 (free tier) |
| **Total cost** | **~₹1,500/mo** |
| **Net profit** | **₹2,499/mo** |
| **Margin** | **~63%** |

### Scale Economics

| Clients | Revenue | Cost | Profit | Margin |
|---|---|---|---|---|
| 1 | ₹3,999 | ₹1,375 | ₹2,624 | 66% |
| 5 | ₹19,995 | ₹6,875 | ₹13,120 | 66% |
| 10 | ₹39,990 | ₹12,750 | ₹27,240 | 68% |
| 50 | ₹1,99,950 | ₹55,000 | ₹1,44,950 | 72% |

Note: At 10+ clients, you'll exceed LiveKit free tier (1,000 min/mo). Ship plan at $50/mo adds 5,000 min. At 50 clients, Scale plan at $500/mo adds 50,000 min.

### vs Vapi Cost (Same 500 calls/mo)

| | ANTIGRAVITY | Vapi + n8n |
|---|---|---|
| Platform | ₹0 (own code) | $50-150 (Vapi) |
| STT/TTS | ₹625 (Sarvam) | Included in Vapi |
| Telephony | ₹750 (Vobiz) | $10+ (Twilio + workaround) |
| LLM | ₹0 (Groq free) | Included in Vapi |
| **Total** | **~₹1,375 (~$16)** | **$60-160 (~₹5,000-13,500)** |

---

## Important: We Do NOT Use Sarvam Samvaad

Sarvam offers two things:

1. **Sarvam APIs** (STT + TTS) — individual speech-to-text and text-to-speech APIs. High quality. This is what we use.
2. **Sarvam Samvaad** — their pre-built conversational agent product. Sounds robotic. This is what we do NOT use.

**Why Samvaad sounds robotic but our approach won't:**

| | Sarvam Samvaad | ANTIGRAVITY |
|---|---|---|
| Orchestration | Sarvam's basic turn-taking | **LiveKit** — adaptive interruptions, backchanneling, greedy inference |
| Endpointing | Fixed timeouts | **LiveKit Turn Detector** — context-aware, dynamic delays |
| Barge-in | None or basic | **LiveKit adaptive** — distinguishes interruptions from "uh-huh" |
| LLM | Whatever Sarvam uses internally | **Groq Llama 3.3 70B** — we control prompt, temperature, streaming |
| Streaming | Unknown | **Full streaming** — STT, LLM, and TTS all stream in parallel |

**The voice is the same** (Sarvam Bulbul v3). The conversation flow is completely different. Think of it as: same engine (Sarvam), different chassis (LiveKit instead of Sarvam's basic orchestration).

We use Sarvam for exactly two things:
```
Sarvam STT (Saaras v3)  →  converts caller's speech to text
Sarvam TTS (Bulbul v3)  →  converts agent's text response to speech
```
Everything in between — turn detection, interruption handling, backchanneling, LLM, streaming — is LiveKit + Groq.

---

## Phone Number Support

| Market | Provider | Number Type | Integration |
|---|---|---|---|
| India (+91) | Vobiz | Local DID | Vobiz SIP → LiveKit |
| US (+1) | LiveKit (1 free) or Twilio | Local/Toll-free | Direct LiveKit or Twilio SIP → LiveKit |
| UK (+44) | Twilio or Telnyx | Local | SIP trunk → LiveKit |
| Global | Twilio / Telnyx / Vobiz | Varies | Additional SIP trunk → same LiveKit setup |

**LiveKit supports multiple SIP trunks.** You can have Vobiz for India and Twilio for US on the same agent.

---

## Natural Conversation Checklist

Every technique Vapi uses, and our equivalent:

| Technique | Vapi | ANTIGRAVITY | Status |
|---|---|---|---|
| Streaming STT | Deepgram/AssemblyAI | Sarvam Saaras v3 WebSocket | Built-in |
| Streaming LLM | OpenAI/Groq | Groq (0.26s TTFT) | Built-in |
| Streaming TTS | ElevenLabs/Rime/Azure | Sarvam Bulbul v3 (sub-250ms) | Built-in |
| Turn detection (endpointing) | Custom fusion model | LiveKit Turn Detector + STT endpointing | Built-in |
| Greedy inference (predict & scrap) | Custom | LiveKit VoicePipelineAgent | Built-in |
| Barge-in / interruption | Sub-100ms abort chain | LiveKit adaptive interruption | Built-in |
| Backchannel filtering | Proprietary model | LiveKit adaptive mode | Built-in |
| False interruption recovery | Resume speaking | `resume_false_interruption=True` | Config |
| Filler injection ("um", "so") | Proprietary model | LLM prompt engineering + Sarvam natural prosody | Prompt |
| Background noise filtering | Proprietary audio model | LiveKit noise cancellation + Silero VAD | Built-in |
| Audio preprocessing | Adaptive thresholding | Sarvam VAD + Silero 4-state machine | Built-in |
| Word-level TTS timestamps | TTS provider timestamps | LiveKit conversation history truncation | Built-in |
| Indian language quality | Deepgram (decent) | Sarvam (best-in-class for Indic) | Superior |
| Code-switching (Tanglish) | Limited | Sarvam native codemix mode | Superior |

**Where Vapi is still better:** Their proprietary endpointing model trained on millions of calls, and their filler injection model. These are their moat.

**Where we are better:** Indian language quality (Sarvam >> Deepgram for Tamil/Hindi), native +91 numbers, 10x lower cost.

**Where we are equal:** Everything else — LiveKit provides the same orchestration primitives.

---

## Current Codebase (Built)

The project is cloned from [toprmrproducer/LIvekitAIVoice](https://github.com/toprmrproducer/LIvekitAIVoice) and fully rewritten to match ANTIGRAVITY specs.

### Project Structure

```
antigravity/
├── agent.py                     # Main agent — inbound + outbound, Sarvam STT/TTS + Groq LLM
├── config.py                    # All settings — providers, prompts, SIP, limits
├── tools.py                     # LLM function tools — save_booking, transfer_call, end_call
├── db/
│   ├── __init__.py
│   └── supabase.py              # Call logging, usage tracking, booking storage
├── create_trunk.py              # Create outbound Vobiz SIP trunk (one-time setup)
├── create_inbound_trunk.py      # Create inbound trunk + dispatch rule (one-time setup)
├── setup_trunk.py               # Update existing trunk credentials
├── list_trunks.py               # List all configured trunks
├── make_call.py                 # Make outbound calls via CLI
├── setup.sh                     # One-command setup: Python + venv + dependencies
├── .env                         # API keys (never commit — in .gitignore)
├── .env.example                 # Template for API keys
├── requirements.txt             # Python dependencies
├── Dockerfile                   # Container deployment
├── docker-compose.yml           # Docker orchestration
└── dashboard/                   # Next.js dashboard (V2 — not yet built)
```

### What's Built vs What's Remaining

| Component | Status | Notes |
|---|---|---|
| `agent.py` — full voice pipeline | **Done** | Sarvam STT + Groq LLM + Sarvam TTS, inbound + outbound |
| `config.py` — all settings | **Done** | Providers, prompts, SIP, limits, Supabase |
| `tools.py` — LLM function calling | **Done** | save_booking, transfer_call, end_call |
| `db/supabase.py` — call logging | **Done** | Logs calls, tracks usage, saves bookings |
| `create_inbound_trunk.py` | **Done** | Sets up inbound calling + dispatch rule |
| `.env` — API keys configured | **Done** | LiveKit, Sarvam, Groq, Supabase connected |
| `setup.sh` — one-command setup | **Done** | Installs Python 3.12, creates venv, installs deps |
| Vobiz SIP trunk | **Pending** | Need Vobiz account + credentials |
| Supabase tables | **Pending** | Need to run SQL schema in Supabase dashboard |
| Console test | **Pending** | Need Python 3.10+ installed (setup.sh handles this) |
| Production deploy | **Pending** | Railway / AWS Mumbai |
| Dashboard UI | **V2** | Next.js + Supabase — not started |

### How to Run

```bash
cd antigravity

# One-time setup (installs Python 3.12, creates venv, installs packages)
./setup.sh

# Test via console (mic/speaker — no phone number needed)
source venv/bin/activate
python agent.py console

# Production mode (listens for LiveKit room connections)
source venv/bin/activate
python agent.py start

# Make an outbound call (needs Vobiz SIP trunk configured)
python make_call.py --to +919876543210
```

### Key Modifications from Original Repo

| Original (LIvekitAIVoice) | ANTIGRAVITY |
|---|---|
| Deepgram STT | **Sarvam Saaras v3** (12 Indian languages, code-mixing) |
| Deepgram/OpenAI TTS | **Sarvam Bulbul v3** (35+ natural Indian voices) |
| OpenAI LLM default | **Groq Llama 3.3 70B** (0.26s TTFT, function calling) |
| Outbound only | **Inbound + Outbound** (create_inbound_trunk.py added) |
| No function calling | **save_booking, transfer_call, end_call** tools |
| No call logging | **Supabase** — calls, bookings, usage tracking |
| No usage limits | **Per-client quotas** — monthly call/minute caps |
| No language detection | **Auto-detect** — Tamil/Hindi/English/mixed via Sarvam |
| English only prompts | **Multilingual** system prompt with code-switching support |
| "Rapid X AI" branding | **ANTIGRAVITY** branding and config |

---

## MVP Build Plan

### Prerequisites

- [x] Sarvam AI API key — configured
- [x] Groq API key — configured
- [x] LiveKit Cloud account — configured
- [x] Supabase project — configured
- [ ] Python 3.10+ installed — run `./setup.sh`
- [ ] Vobiz account — sign up at vobiz.ai, get SIP credentials

### Day 1: Console Test + Quality Tuning (TODAY)

- [ ] Run `./setup.sh` to install Python 3.12 + dependencies
- [ ] Run `python agent.py console` — first voice conversation test
- [ ] Test English, Tamil, Hindi, and Tanglish in same session
- [ ] Try different Sarvam voices — edit `DEFAULT_TTS_VOICE` in config.py (kavya, priya, rohan, shubh)
- [ ] Tune system prompt for natural speech
- [ ] Test function calling — say "I want to book an appointment for tomorrow at 3pm"
- [ ] Test transfer — say "Can I speak to the doctor?"
- [ ] Run Supabase SQL schema (from Database Schema section above) in Supabase dashboard

### Day 2: Telephony (Vobiz)

- [ ] Sign up at vobiz.ai, get SIP credentials
- [ ] Run `python create_trunk.py` — create outbound SIP trunk
- [ ] Run `python create_inbound_trunk.py` — create inbound trunk + dispatch rule
- [ ] Configure Vobiz to forward inbound calls to LiveKit SIP URI
- [ ] Add Vobiz credentials to `.env`
- [ ] Make first real phone call — dial +91 number, hear AI respond
- [ ] Test outbound: `python make_call.py --to +91XXXXXXXXXX`

### Day 3: Polish + Deploy

- [ ] Tune endpointing delays for natural pauses
- [ ] Test interruption handling — talk over the agent
- [ ] Test silence timeout — stay quiet for 10s
- [ ] Deploy agent to Railway / AWS Mumbai
- [ ] End-to-end test on deployed server
- [ ] Record demo call — clean 60-second showcase

### Day 4-5: First Client

- [ ] Customize system prompt for first client's business
- [ ] Configure business hours, services, transfer number
- [ ] Pitch first client — play demo recording
- [ ] Deploy their config, go live

---

## Multi-Channel: Voice + WhatsApp (V3)

The same AI agent serves both phone calls and WhatsApp — same LLM, same prompts, same tools, same database. Only the input/output channel changes.

### Architecture: One Agent, Two Channels

```
Client's AI Receptionist
        │
        ├── Phone call (+91) → Vobiz → LiveKit → Voice Pipeline
        │       Input: live audio stream
        │       Output: live audio stream
        │       Needs: LiveKit, Vobiz, Sarvam STT, Sarvam TTS, Groq
        │
        └── WhatsApp message → Meta Business API → Text Pipeline
                Input: text (or voice note)
                Output: text (or audio reply)
                Needs: Meta WhatsApp API, Groq, (Sarvam STT/TTS for voice notes only)
```

### What's Shared vs Channel-Specific

| Component | Voice (Phone) | WhatsApp | Shared? |
|---|---|---|---|
| Groq LLM + system prompts | Yes | Yes | **100% shared** |
| Function calling (booking, transfer) | Yes | Yes | **100% shared** |
| Supabase (logs, bookings, clients) | Yes | Yes | **100% shared** — add `channel` column |
| Agent config (per client) | Yes | Yes | **100% shared** |
| LiveKit | Yes | No | Voice only |
| Vobiz SIP | Yes | No | Voice only |
| Sarvam STT | Yes | Only for voice notes | Mostly voice |
| Sarvam TTS | Yes | Only for audio replies | Mostly voice |
| Meta WhatsApp API | No | Yes | WhatsApp only |

### WhatsApp Flow

```
Customer sends WhatsApp message
        │
        ▼
   Meta WhatsApp Business API (webhook to FastAPI server)
        │
        ├── Text message → Groq LLM → Reply text → WhatsApp API → Customer
        │
        └── Voice note → Sarvam STT → Groq LLM → Text reply → WhatsApp API → Customer
                                                 └→ (optional) Sarvam TTS → Audio reply
```

### Pricing Tiers (V2+)

| Plan | Channels | Price (India) | Price (US/Global) |
|---|---|---|---|
| Basic | Voice inbound only | ₹3,999/mo | $99/mo |
| Pro | Voice + WhatsApp | ₹6,999/mo | $149/mo |
| Business | Voice + WhatsApp + Outbound campaigns | ₹12,999/mo | $249/mo |
| Enterprise | All + white-label + API access | Custom | Custom |

### When to Build WhatsApp

**Not now.** WhatsApp is V3 (week 7-10). The voice agent is harder and more differentiated — anyone can build a WhatsApp chatbot. A natural-sounding Indian voice agent is rare. Build voice first, prove it works, add WhatsApp as an upsell.

---

## What Is NOT in MVP

- Dashboard UI (V1-V2)
- Multi-tenant self-serve (V2)
- Outbound campaigns (V1)
- Automated billing / Razorpay (V2)
- Analytics / reporting UI (V2)
- Call recording playback (V1)
- WhatsApp integration (V3)
- CRM integration (V3)
- Custom voice cloning (V3)
- Global languages beyond Indian (V3)

---

## Post-MVP Roadmap

```
MVP (Week 1)
└── 1 agent, 1 client, hardcoded config, inbound voice only
    LiveKit + Vobiz + Sarvam + Groq Llama 3.3 70B, usage tracking in Supabase
        │
V1 (Week 2-3)
└── 3-5 clients, basic API for agent config, call logs API
    Outbound calling, call recording, contact logging
    Price: ₹3,999/mo (Basic plan — voice inbound only)
        │
V2 (Week 4-6)
└── Dashboard (Next.js + Supabase)
    Agent builder, call analytics, booking calendar, Razorpay billing
    Self-serve onboarding, multi-tenant
    Price: ₹3,999/mo Basic, ₹6,999/mo Pro (voice + more features)
        │
V3 (Week 7-10)
└── WhatsApp AI agent (same LLM, same prompts, new channel)
    All 11 Indian languages, outbound campaigns with CSV upload
    CRM sync, demo page builder
    Price: ₹6,999/mo Pro (voice + WhatsApp), ₹12,999/mo Business (+ campaigns)
        │
V4 (Week 11-16)
└── US/UK/global numbers (Twilio SIP trunk alongside Vobiz)
    White-label dashboard, partner program, API access
    Custom voice cloning, enterprise features
    Price: $99-249/mo (global pricing)
```

---

## Success Criteria

- [ ] Incoming call answered within 2 rings
- [ ] End-to-end latency under 800ms (p95)
- [ ] Conversation sounds natural — no robotic pauses or awkward interruptions
- [ ] Correctly handles Tamil, English, Hindi, and code-switching in same call
- [ ] Barge-in works — caller can interrupt, agent stops and listens
- [ ] Backchannel filtered — "uh-huh" doesn't interrupt the agent
- [ ] Books appointment accurately via function calling
- [ ] Call log saved with full transcript, duration, and cost
- [ ] Usage limits enforced — calls rejected gracefully when quota exceeded
- [ ] Silence timeout prompts "Are you still there?"
- [ ] Error fallback plays graceful message instead of dead air
- [ ] Concurrent calls handled without state leakage
- [ ] First client live and paying within 1 week of build start

---

## APIs & Signups

| Service | URL | Status | Free Tier |
|---|---|---|---|
| Sarvam AI | sarvam.ai | **Configured** | ₹1,000 free credits |
| Groq | console.groq.com | **Configured** | 6,000 req/day |
| LiveKit Cloud | livekit.io | **Configured** | 1,000 agent min/mo |
| Supabase | supabase.com | **Configured** (tables pending) | 500MB, 50K rows |
| Vobiz | vobiz.ai | **Pending** — need account | Contact for pricing |
| Railway | railway.app | **Pending** — for deploy | $5/mo free credits |

**Note:** API keys are stored in `antigravity/.env` (gitignored). Rotate keys after testing since they were shared in conversation.

---

*ANTIGRAVITY — Vapi quality. Indian price. You own it. Voice today, WhatsApp tomorrow.*
