"""Agent IA de support client : e-mail -> recherche (PDF + commandes) -> brouillon de réponse."""

from __future__ import annotations

from datetime import date

from .agent import AgentResult, SupportAgent
from .config import Settings
from .knowledge_base import KnowledgeBase, LocalEmbedder, OpenAIEmbedder
from .orders import OrderStore

__all__ = ["AgentResult", "SupportAgent", "Settings", "build_agent"]


def build_agent(settings: Settings | None = None, client=None) -> SupportAgent:
    settings = settings or Settings.from_env()
    if client is None:
        if not settings.api_key:
            raise SystemExit("Clé API manquante : copiez .env.example en .env et renseignez LLM_API_KEY.")
        from openai import OpenAI
        client = OpenAI(api_key=settings.api_key, base_url=settings.base_url, max_retries=5)

    embedder = (LocalEmbedder() if settings.embedding_model == "local"
                else OpenAIEmbedder(client, settings.embedding_model))
    kb = KnowledgeBase.build(settings.knowledge_base_dir, embedder, cache_dir=settings.cache_dir)
    return SupportAgent(client, settings.chat_model, kb, OrderStore(settings.orders_file),
                        today=date.today().isoformat())
