"""Configuration lue depuis les variables d'environnement (ou un fichier .env)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")


@dataclass(frozen=True)
class Settings:
    api_key: str | None
    base_url: str | None
    chat_model: str
    embedding_model: str
    knowledge_base_dir: Path
    orders_file: Path
    inbox_dir: Path
    output_dir: Path
    cache_dir: Path

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            api_key=os.getenv("LLM_API_KEY") or os.getenv("OPENAI_API_KEY"),
            # Laisser vide pour OpenAI. Pour Gemini (offre gratuite) :
            # https://generativelanguage.googleapis.com/v1beta/openai/
            base_url=os.getenv("LLM_BASE_URL") or None,
            chat_model=os.getenv("LLM_MODEL", "gpt-4.1-mini"),
            # "local" = recherche lexicale sans appel API (utile hors ligne et pour les tests)
            embedding_model=os.getenv("EMBEDDING_MODEL", "text-embedding-3-small"),
            knowledge_base_dir=PROJECT_ROOT / "data" / "knowledge_base",
            orders_file=PROJECT_ROOT / "data" / "orders.json",
            inbox_dir=PROJECT_ROOT / "data" / "inbox",
            output_dir=PROJECT_ROOT / "out",
            cache_dir=PROJECT_ROOT / ".cache",
        )
