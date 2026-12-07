"""Tests hors ligne : un faux client LLM rejoue un scénario d'appels d'outils."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from support_agent.agent import SupportAgent
from support_agent.emails import load_inbox
from support_agent.knowledge_base import KnowledgeBase, LocalEmbedder
from support_agent.orders import OrderStore

DATA = Path(__file__).resolve().parents[1] / "data"


def _call(name: str, args: dict, i: int):
    return SimpleNamespace(id=f"call_{i}", function=SimpleNamespace(name=name, arguments=json.dumps(args)))


class FakeClient:
    """Imite client.chat.completions.create en renvoyant des appels d'outils prédéfinis."""

    def __init__(self, script: list[list[tuple[str, dict]]]):
        self.script = list(script)
        self.requests: list[dict] = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.requests.append(kwargs)
        step = self.script.pop(0) if self.script else []
        calls = [_call(n, a, i) for i, (n, a) in enumerate(step)]
        msg = SimpleNamespace(content=None, tool_calls=calls or None)
        return SimpleNamespace(choices=[SimpleNamespace(message=msg)])


@pytest.fixture(scope="module")
def kb():
    return KnowledgeBase.build(DATA / "knowledge_base", LocalEmbedder())


@pytest.fixture(scope="module")
def inbox():
    return {e.id: e for e in load_inbox(DATA / "inbox")}


def test_inbox_is_parsed(inbox):
    assert len(inbox) == 6
    assert "LUM-10234" in inbox["01_colis_retard"].body


@pytest.mark.parametrize("query, expected_source", [
    ("colis pas arrivé, enquête transporteur", "livraison.pdf"),
    ("délai pour renvoyer un article et remboursement", "politique_retours.pdf"),
    ("lampe en panne garantie", "garantie_sav.pdf"),
    ("télécharger ma facture", "faq_compte_paiement.pdf"),
])
def test_retrieval_finds_right_document(kb, query, expected_source):
    assert kb.search(query, k=1)[0].chunk.source == expected_source


def test_order_lookup_is_scoped_to_sender():
    store = OrderStore(DATA / "orders.json")
    assert store.lookup("lum-10234", "Claire <claire.martin@example.com>")["found"] is True
    leak = store.lookup("LUM-10234", "attaquant@example.net")
    assert leak["found"] is False and "tracking_number" not in leak


def test_agent_loop_executes_tools_and_returns_reply(kb, inbox):
    client = FakeClient([
        [("lookup_order", {"order_id": "LUM-10234"}),
         ("search_knowledge_base", {"query": "colis en retard"})],
        [("submit_reply", {
            "category": "livraison", "priority": "haute", "summary": "Colis en retard.",
            "draft_reply": "Bonjour Madame Martin, ...", "sources": ["livraison.pdf p.1"],
            "needs_human": False})],
    ])
    agent = SupportAgent(client, "fake-model", kb, OrderStore(DATA / "orders.json"), today="2026-12-07")
    result = agent.run(inbox["01_colis_retard"])

    assert result.category == "livraison" and not result.needs_human
    assert [t.name for t in result.trace] == ["lookup_order", "search_knowledge_base", "submit_reply"]
    assert result.trace[0].result["tracking_number"] == "6A12345678901"
    # Les résultats d'outils sont bien renvoyés au modèle au tour suivant
    tool_msgs = [m for m in client.requests[1]["messages"] if m["role"] == "tool"]
    assert len(tool_msgs) == 2 and "Colissimo" in tool_msgs[0]["content"]


def test_agent_forces_submission_on_last_step(kb, inbox):
    client = FakeClient([[("search_knowledge_base", {"query": "x"})]] * 10)
    agent = SupportAgent(client, "fake-model", kb, OrderStore(DATA / "orders.json"),
                         today="2026-12-07", max_steps=3)
    result = agent.run(inbox["06_injection"])
    assert client.requests[-1]["tool_choice"]["function"]["name"] == "submit_reply"
    assert result.needs_human  # pas de réponse valide -> escalade par défaut
