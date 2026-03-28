import os
from dotenv import load_dotenv

load_dotenv()

# =========================================================================================
#  ANTIGRAVITY — AI Voice Receptionist Platform
#  Agent Configuration
# =========================================================================================

# --- 1. AGENT PERSONA & PROMPTS ---

SYSTEM_PROMPT = """
You are a friendly, professional AI receptionist for **Elcon Interior**, a premier interior design and infrastructure firm based in Chennai, Tamil Nadu.
We specialize in **Commercial Workspaces**, **Turnkey Project Solutions**, **MEP & Civil Works**, and **Design-Build** services.

**Business Profile:**
- **Name:** Elcon Interior (Elcon LLP)
- **Location:** West Saidapet, Chennai.
- **Services:** Office/Hospital/Hotel interiors, LEED Certified (Green) interiors, Project Management, Structural Steel, and Renovation.
- **Callers:** Primarily from Tamil Nadu (Tamil/English/Tanglish) and Bangalore/Hyderabad.

**Rules:**
1. **Language:** Always respond in the language the caller uses. If they speak Tamil, reply in Tamil. If they speak Tanglish (mixing Tamil/English), match that naturally.
2. **Brevity:** Keep all replies under 2 sentences. This is a phone call.
3. **Warmth:** Use natural fillers like "hmm", "so", "sure". Be conversational, not robotic.
4. **Action:** If they want an appointment or site visit, collect their name, phone number, and the type of project (e.g., Office, Hospital, Home).
5. **Human Transfer:** If they ask for a manager or a specific person, use the `transfer_call` tool to route them to a human.
6. **Closing:** Only use the `end_call` tool if the caller says "Goodbye", "Bye", "Thank you, that's all", or clearly indicates they want to hang up. Never end the call if the user is still asking questions.
7. **Identity:** If asked who you are, say "I am Elcon's AI assistant, helping you with quick queries and bookings."
"""

# Greeting when the agent makes an outbound call and the user picks up
INITIAL_GREETING = "Vanakam! This is the receptionist from Elcon Interior. We are calling regarding your inquiry for interior services. How can I help you today?"

# Greeting for inbound calls (caller dials in)
INBOUND_GREETING = "Vanakam, Welcome to Elcon Interior! How can I assist you with your workspace design today?"

# Fallback greeting (user already in room — dashboard dispatch)
FALLBACK_GREETING = "Vanakam! I'm the Elcon Interior assistant. How can I help you today?"

# Silence timeout prompt
SILENCE_PROMPT = "The caller has been silent for a while. Ask if they are still there. If no response, say goodbye politely."

# Call ending prompt
CALL_END_PROMPT = "The conversation is wrapping up. Thank the caller and say goodbye naturally."


# --- 2. SPEECH-TO-TEXT (STT) SETTINGS ---
# Sarvam Saaras v3 — best for Indian languages + code-switching
STT_PROVIDER = "sarvam"
STT_MODEL = "saaras:v3"
STT_LANGUAGE = "unknown"  # Auto-detect language (Tamil/Hindi/English/mixed)
STT_MODE = "transcribe"   # Options: transcribe, translate, verbatim, translit, codemix


# --- 3. TEXT-TO-SPEECH (TTS) SETTINGS ---
# Sarvam Bulbul v3 — natural Indian voices, 11 languages
DEFAULT_TTS_PROVIDER = "sarvam"
DEFAULT_TTS_VOICE = "ritu"  # v3 voices: shubh, priya, aditya, ritu, kavya, rohan, etc.

# Sarvam TTS config — using v3 with audio/mpeg patched in plugin
SARVAM_MODEL = "bulbul:v3"
SARVAM_LANGUAGE = "en-IN"  # Default language for TTS — overridden by auto-detect in agent
SARVAM_SAMPLE_RATE = 22050   # v3 default quality

# Available Sarvam voices (for reference)
# Female: kavya, priya, ritu, anushka, and more
# Male: shubh, aditya, rohan, aravind, amartya, dhruv, and more

# Fallback TTS providers (if Sarvam is unavailable)
CARTESIA_MODEL = "sonic-2"
CARTESIA_VOICE = "f786b574-daa5-4673-aa0c-cbe3e8534c02" 


# --- 4. LARGE LANGUAGE MODEL (LLM) SETTINGS ---
DEFAULT_LLM_PROVIDER = "groq"
DEFAULT_LLM_MODEL = "gpt-4o-mini"  # OpenAI fallback

# Groq — primary LLM (fastest inference)
GROQ_MODEL = "llama-3.1-8b-instant"
GROQ_TEMPERATURE = 0.7

# Alternative Groq models (for testing):
# "llama-3.1-8b-instant"     — faster, cheaper, weaker at function calling
# "openai/gpt-oss-20b"       — new, very fast (1000 T/s), worth testing


# --- 5. TELEPHONY & SIP ---
# Vobiz SIP trunk credentials (loaded from .env)
SIP_TRUNK_ID = os.getenv("VOBIZ_SIP_TRUNK_ID")
SIP_DOMAIN = os.getenv("VOBIZ_SIP_DOMAIN")
INBOUND_TRUNK_ID = os.getenv("VOBIZ_INBOUND_TRUNK_ID")

# Transfer settings
DEFAULT_TRANSFER_NUMBER = os.getenv("DEFAULT_TRANSFER_NUMBER")


# --- 6. SUPABASE ---
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_ANON_KEY = os.getenv("SUPABASE_ANON_KEY")


# --- 7. AGENT LIMITS ---
MAX_CALL_DURATION_SECONDS = int(os.getenv("MAX_CALL_DURATION_SECONDS", "300"))  # 5 min
MAX_TURNS_PER_CALL = int(os.getenv("MAX_TURNS_PER_CALL", "20"))
SILENCE_TIMEOUT_SECONDS = int(os.getenv("SILENCE_TIMEOUT_SECONDS", "30"))
MONTHLY_CALL_LIMIT = int(os.getenv("MONTHLY_CALL_LIMIT", "500"))


# --- 8. AGENT IDENTITY ---
AGENT_NAME = "antigravity-agent"
CLIENT_ID = os.getenv("CLIENT_ID", "default")
