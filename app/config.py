"""Settings, read from the environment or a local .env file."""
import os

from dotenv import load_dotenv

load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
CHAT_MODEL = os.getenv("CHAT_MODEL", "openai/gpt-oss-120b")
CLASSIFIER_MODEL = os.getenv("CLASSIFIER_MODEL", "openai/gpt-oss-20b")
STT_MODEL = os.getenv("STT_MODEL", "whisper-large-v3-turbo")
TTS_MODEL = os.getenv("TTS_MODEL", "canopylabs/orpheus-v1-english")
TTS_VOICE = os.getenv("TTS_VOICE", "hannah")

# Runs on our own machine, so policy search needs no key and no network.
EMBED_MODEL = "sentence-transformers/all-MiniLM-L6-v2"

AGENT_DATABASE_URL = os.getenv(
    "AGENT_DATABASE_URL", "postgresql://agent_app:local-agent@localhost:5432/helpdesk"
)
MCP_DATABASE_URL = os.getenv(
    "MCP_DATABASE_URL", "postgresql://mcp_server:local-mcp@localhost:5432/helpdesk"
)
MCP_URL = os.getenv("MCP_URL", "http://localhost:9000/mcp")
