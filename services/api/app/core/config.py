"""
Application settings loaded from environment variables and optional `.env`.

WHY pydantic-settings: beginners get validation plus clear errors when a value
is wrong, and `.env` support matches the Electron/Vite workflow.
"""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.tier_a import tier_a_apps_csv
from app.core.tier_c import default_finder_roots_csv


def _service_root() -> Path:
    """Resolve the `services/api/` folder (parent of `app/`) for stable relative paths."""
    return Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Runtime configuration — override via environment or `.env` at repo root."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env", "../../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    omniboard_api_host: str = Field(default="127.0.0.1", alias="OMNIBOARD_API_HOST")
    omniboard_api_port: int = Field(default=8765, alias="OMNIBOARD_API_PORT")

    omniboard_sqlite_url: str = Field(
        default="sqlite:///./data/omniboard.db",
        alias="OMNIBOARD_SQLITE_URL",
    )

    omniboard_chroma_path: str = Field(default="./data/chroma", alias="OMNIBOARD_CHROMA_PATH")

    ollama_host: str = Field(default="http://127.0.0.1:11434", alias="OLLAMA_HOST")
    omniboard_inference_remote_url: str = Field(
        default="",
        alias="OMNIBOARD_INFERENCE_REMOTE_URL",
        description=(
            "Optional LAN MLX/Ollama brain, e.g. http://192.168.1.10:11434 on an M-series Mac. "
            "When set, all chat routes through this host instead of OLLAMA_HOST."
        ),
    )
    omniboard_default_model: str = Field(default="llama3.2", alias="OMNIBOARD_DEFAULT_MODEL")
    omniboard_fast_model: str = Field(
        default="",
        alias="OMNIBOARD_FAST_MODEL",
        description=(
            "Optional smaller/faster model for short non-action chat (Ollama name or MLX repo). "
            "Leave empty to always use the default model."
        ),
    )

    omniboard_inference_engine: str = Field(
        default="auto",
        alias="OMNIBOARD_INFERENCE_ENGINE",
        description=(
            "LLM backend: auto (MLX on Apple Silicon, Ollama on Intel/Linux), "
            "mlx, or ollama."
        ),
    )
    omniboard_mlx_model: str = Field(
        default="mlx-community/Meta-Llama-3.1-8B-Instruct-4bit",
        alias="OMNIBOARD_MLX_MODEL",
        description="Hugging Face repo for mlx-lm load() — 8B class for quality on Apple Silicon.",
    )
    omniboard_mlx_max_tokens: int = Field(
        default=512,
        alias="OMNIBOARD_MLX_MAX_TOKENS",
        description="Max new tokens per MLX completion (voice replies stay shorter via prompts).",
    )
    omniboard_mlx_use_ollama_tool_rounds: bool = Field(
        default=False,
        alias="OMNIBOARD_MLX_USE_OLLAMA_TOOL_ROUNDS",
        description=(
            "If true while engine=mlx, Ollama HTTP handles native tool_calls rounds. "
            "Default false — faster path uses regex/fast tools then MLX stream only."
        ),
    )

    omniboard_cors_origins: str = Field(
        default="http://127.0.0.1:5173,http://localhost:5173",
        alias="OMNIBOARD_CORS_ORIGINS",
    )

    omniboard_whisper_model: str = Field(
        default="tiny",
        alias="OMNIBOARD_WHISPER_MODEL",
        description="faster-whisper model; tiny is fastest on CPU for orb voice.",
    )
    omniboard_whisper_device: str = Field(default="cpu", alias="OMNIBOARD_WHISPER_DEVICE")
    omniboard_whisper_compute_type: str = Field(
        default="int8",
        alias="OMNIBOARD_WHISPER_COMPUTE_TYPE",
    )

    omniboard_upload_dir: str = Field(default="./data/uploads", alias="OMNIBOARD_UPLOAD_DIR")

    omniboard_automation_allowed_commands: str = Field(
        default="echo,xdg-open",
        alias="OMNIBOARD_AUTOMATION_ALLOWED_COMMANDS",
    )

    omniboard_automation_allowed_apps: str = Field(
        default_factory=tier_a_apps_csv,
        alias="OMNIBOARD_AUTOMATION_ALLOWED_APPS",
        description=(
            "Comma-separated allow-list for POST /automation/launch-app: on macOS, "
            "names for `open -a` (e.g. Safari,Calculator); on Linux, .desktop basenames for gtk-launch/gio."
        ),
    )

    omniboard_files_workspace: str = Field(
        default="./data/files_workspace",
        alias="OMNIBOARD_FILES_WORKSPACE",
        description="Default sandbox root for /files/* endpoints.",
    )

    omniboard_finder_allowed_roots: str = Field(
        default_factory=default_finder_roots_csv,
        alias="OMNIBOARD_FINDER_ALLOWED_ROOTS",
        description=(
            "Comma-separated directories Tier C may open or list in Finder "
            "(default: ~/Documents, ~/Downloads, ~/Desktop, ~)."
        ),
    )

    omniboard_web_search_engine: str = Field(
        default="auto",
        alias="OMNIBOARD_WEB_SEARCH_ENGINE",
        description="Tier D web search routing: auto | safari | browser (Playwright).",
    )

    omniboard_voice_use_stub: bool = Field(
        default=False,
        alias="OMNIBOARD_VOICE_USE_STUB",
        description="If true, skip faster-whisper and return a deterministic stub transcript.",
    )

    omniboard_tts_enabled: bool = Field(
        default=True,
        alias="OMNIBOARD_TTS_ENABLED",
        description="If true, POST /voice/speak may synthesize audio (macOS uses `say`).",
    )
    omniboard_tts_voice: str = Field(
        default="Samantha",
        alias="OMNIBOARD_TTS_VOICE",
        description="macOS `say -v` voice name when using the built-in backend.",
    )
    omniboard_tts_backend: str = Field(
        default="auto",
        alias="OMNIBOARD_TTS_BACKEND",
        description="TTS backend: auto | say | piper",
    )
    omniboard_piper_bin: str | None = Field(
        default=None,
        alias="OMNIBOARD_PIPER_BIN",
        description="Path to piper binary; falls back to PIPER_BIN env and PATH.",
    )
    omniboard_piper_model: str | None = Field(
        default=None,
        alias="OMNIBOARD_PIPER_MODEL",
        description="Path to Piper .onnx voice model file.",
    )

    # Logging / HTTP observability
    omniboard_log_json: bool = Field(default=True, alias="OMNIBOARD_LOG_JSON")
    omniboard_log_level: str = Field(default="INFO", alias="OMNIBOARD_LOG_LEVEL")
    omniboard_enable_request_id_middleware: bool = Field(
        default=True,
        alias="OMNIBOARD_ENABLE_REQUEST_ID_MIDDLEWARE",
    )
    omniboard_enable_access_log_middleware: bool = Field(
        default=True,
        alias="OMNIBOARD_ENABLE_ACCESS_LOG_MIDDLEWARE",
    )

    # Observation scaffolding (disabled by default — see `app/observation/`)
    omniboard_observation_enabled: bool = Field(default=False, alias="OMNIBOARD_OBSERVATION_ENABLED")
    omniboard_observation_capture_interval_sec: int = Field(
        default=0,
        alias="OMNIBOARD_OBSERVATION_CAPTURE_INTERVAL_SEC",
        description="Reserved for future capture loops; 0 means inactive.",
    )
    omniboard_observation_jsonl_path: str = Field(
        default="",
        alias="OMNIBOARD_OBSERVATION_JSONL_PATH",
        description="Optional relative path under services/api for append-only JSONL mirror.",
    )
    omniboard_observation_task_mode: bool = Field(
        default=True,
        alias="OMNIBOARD_OBSERVATION_TASK_MODE",
        description=(
            "When observation is enabled, prefer AX + low-rate frames during active tasks "
            "instead of continuous screen video to the model."
        ),
    )
    omniboard_observation_frontmost_poll_sec: int = Field(
        default=90,
        alias="OMNIBOARD_OBSERVATION_FRONTMOST_POLL_SEC",
        description="Interval for optional macOS frontmost-app polling when toggles + env allow.",
    )

    omniboard_research_agent_enabled: bool = Field(
        default=False,
        alias="OMNIBOARD_RESEARCH_AGENT_ENABLED",
        description="Reserved — research stub does not call the LLM until a consumer exists.",
    )

    omniboard_schedule_poll_sec: int = Field(default=30, alias="OMNIBOARD_SCHEDULE_POLL_SEC")
    omniboard_workflow_max_steps: int = Field(default=12, alias="OMNIBOARD_WORKFLOW_MAX_STEPS")
    omniboard_workflow_min_occurrences: int = Field(default=2, alias="OMNIBOARD_WORKFLOW_MIN_OCCURRENCES")

    omniboard_ollama_max_retries: int = Field(default=3, alias="OMNIBOARD_OLLAMA_MAX_RETRIES")
    omniboard_ollama_retry_backoff_sec: float = Field(default=0.4, alias="OMNIBOARD_OLLAMA_RETRY_BACKOFF_SEC")

    # OpenHuman sidecar (vendored GPL source under vendor/openhuman/)
    omniboard_openhuman_enabled: bool = Field(
        default=False,
        alias="OMNIBOARD_OPENHUMAN_ENABLED",
        description="If true, expose /integrations/openhuman/* and allow RPC proxy to openhuman-core.",
    )
    omniboard_openhuman_rpc_url: str = Field(
        default="http://127.0.0.1:7788",
        alias="OMNIBOARD_OPENHUMAN_RPC_URL",
        description="OpenHuman core base URL (client appends /rpc).",
    )
    omniboard_openhuman_rpc_token: str = Field(
        default="",
        alias="OMNIBOARD_OPENHUMAN_RPC_TOKEN",
        description="Optional Bearer token for core RPC when configured upstream.",
    )
    omniboard_openhuman_rpc_timeout_sec: float = Field(
        default=120.0,
        alias="OMNIBOARD_OPENHUMAN_RPC_TIMEOUT_SEC",
    )
    omniboard_openhuman_compact_context: bool = Field(
        default=True,
        alias="OMNIBOARD_OPENHUMAN_COMPACT_CONTEXT",
        description="Apply TokenJuice-style compaction to memory snippets before chat.",
    )

    omniboard_reasoning_enabled: bool = Field(
        default=True,
        alias="OMNIBOARD_REASONING_ENABLED",
        description=(
            "Use OpenHuman-adapted prompts, intent hints, and per-turn memory injection "
            "(soul/identity/orchestrator) for chat."
        ),
    )

    omniboard_agent_tools_enabled: bool = Field(
        default=True,
        alias="OMNIBOARD_AGENT_TOOLS_ENABLED",
        description="Enable Ollama tool loop (launch_app, get_frontmost_app, list_allowed_apps) in chat.",
    )

    omniboard_comprehension_enabled: bool = Field(
        default=True,
        alias="OMNIBOARD_COMPREHENSION_ENABLED",
        description="P1: rule-based multi-task comprehension before Ollama tool loop.",
    )
    omniboard_comprehension_min_confidence: float = Field(
        default=0.55,
        alias="OMNIBOARD_COMPREHENSION_MIN_CONFIDENCE",
        description="Minimum per-task confidence to run deterministic TaskGraph executor.",
    )
    omniboard_comprehension_context_turns: int = Field(
        default=3,
        alias="OMNIBOARD_COMPREHENSION_CONTEXT_TURNS",
        description="Prior user turns passed into comprehension for anaphora (this/that).",
    )
    omniboard_comprehension_mode: str = Field(
        default="hybrid",
        alias="OMNIBOARD_COMPREHENSION_MODE",
        description="Intent planning: rules (regex only), hybrid (rules then LLM), llm (JSON intents only).",
    )
    omniboard_intent_model: str = Field(
        default="",
        alias="OMNIBOARD_INTENT_MODEL",
        description="Ollama/MLX model for JSON intent classification; falls back to fast then default model.",
    )
    omniboard_skip_llm_aggregator: bool = Field(
        default=True,
        alias="OMNIBOARD_SKIP_LLM_AGGREGATOR",
        description="When true, comprehension path uses template aggregator (no final Ollama pass).",
    )

    omniboard_safari_search_engine: str = Field(
        default="google",
        alias="OMNIBOARD_SAFARI_SEARCH_ENGINE",
        description="Search engine for safari_search: google or duckduckgo.",
    )
    omniboard_safari_serp_wait_sec: float = Field(
        default=2.8,
        alias="OMNIBOARD_SAFARI_SERP_WAIT_SEC",
        description="Seconds to wait before reading Safari SERP DOM.",
    )

    omniboard_wake_word_enabled: bool = Field(
        default=True,
        alias="OMNIBOARD_WAKE_WORD_ENABLED",
        description="When true, desktop overlay may listen for the wake phrase.",
    )
    omniboard_wake_word_phrase: str = Field(
        default="wake up",
        alias="OMNIBOARD_WAKE_WORD_PHRASE",
        description="Substring to match in continuous speech recognition transcripts.",
    )
    omniboard_wake_engine: str = Field(
        default="auto",
        alias="OMNIBOARD_WAKE_ENGINE",
        description="Wake engine: auto (Porcupine if access key set), porcupine, or legacy (Web Speech/Whisper).",
    )
    omniboard_porcupine_keyword: str = Field(
        default="jarvis",
        alias="OMNIBOARD_PORCUPINE_KEYWORD",
        description="Built-in Porcupine keyword name (jarvis, computer, porcupine, …) when not using a custom .ppn.",
    )
    omniboard_ui_fullscreen: bool = Field(
        default=True,
        alias="OMNIBOARD_UI_FULLSCREEN",
        description="When true, Electron main window opens maximized (Cursor-style workspace).",
    )
    omniboard_voice_continuous: bool = Field(
        default=True,
        alias="OMNIBOARD_VOICE_CONTINUOUS",
        description=(
            "After wake word or a completed command, auto-start listening again "
            "(no orb tap) until you say goodbye/stop."
        ),
    )

    @property
    def effective_ollama_host(self) -> str:
        """LAN MLX/Ollama brain when OMNIBOARD_INFERENCE_REMOTE_URL is set, else OLLAMA_HOST."""
        remote = (self.omniboard_inference_remote_url or "").strip()
        if remote:
            return remote.rstrip("/")
        return self.ollama_host.rstrip("/")

    @property
    def cors_origin_list(self) -> List[str]:
        """Parse comma-separated CORS origins into a list."""
        return [o.strip() for o in self.omniboard_cors_origins.split(",") if o.strip()]

    @property
    def sqlite_url_resolved(self) -> str:
        """
        Ensure SQLite URLs use an absolute path when relative.

        WHY: uvicorn's cwd is usually `services/api/`, but being explicit avoids surprises.
        """
        url = self.omniboard_sqlite_url
        if url.startswith("sqlite:///./"):
            rel = url.removeprefix("sqlite:///./")
            path = (_service_root() / rel).resolve()
            path.parent.mkdir(parents=True, exist_ok=True)
            return f"sqlite:///{path}"
        return url

    @property
    def chroma_path_resolved(self) -> Path:
        path = Path(self.omniboard_chroma_path)
        if not path.is_absolute():
            path = (_service_root() / path).resolve()
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def upload_dir_resolved(self) -> Path:
        path = Path(self.omniboard_upload_dir)
        if not path.is_absolute():
            path = (_service_root() / path).resolve()
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def files_workspace_resolved(self) -> Path:
        path = Path(self.omniboard_files_workspace)
        if not path.is_absolute():
            path = (_service_root() / path).resolve()
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def finder_allowed_roots_resolved(self) -> List[Path]:
        roots: List[Path] = []
        for part in self.omniboard_finder_allowed_roots.split(","):
            raw = part.strip()
            if not raw:
                continue
            roots.append(Path(raw).expanduser().resolve())
        return roots

    @property
    def allowed_command_names(self) -> List[str]:
        return [
            c.strip()
            for c in self.omniboard_automation_allowed_commands.split(",")
            if c.strip()
        ]

    @property
    def allowed_app_ids(self) -> List[str]:
        """App names (macOS `open -a`) or .desktop basenames (Linux) from explicit configuration."""
        return [
            a.strip()
            for a in self.omniboard_automation_allowed_apps.split(",")
            if a.strip()
        ]

    @field_validator("omniboard_whisper_device")
    @classmethod
    def device_ok(cls, v: str) -> str:
        allowed = {"cpu", "cuda", "auto"}
        if v not in allowed:
            raise ValueError(f"OMNIBOARD_WHISPER_DEVICE must be one of {allowed}")
        return v


@lru_cache
def get_settings() -> Settings:
    """Single cached settings instance — avoids re-parsing env on every request."""
    return Settings()
