"""Base de connaissances : lecture des PDF, découpage en passages et recherche sémantique (RAG)."""

from __future__ import annotations

import hashlib
import json
import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import numpy as np
from pypdf import PdfReader


@dataclass(frozen=True)
class Chunk:
    source: str  # nom du fichier PDF
    page: int
    text: str

    @property
    def citation(self) -> str:
        return f"{self.source} p.{self.page}"


@dataclass(frozen=True)
class SearchHit:
    chunk: Chunk
    score: float


class Embedder(Protocol):
    name: str

    def embed(self, texts: list[str]) -> np.ndarray: ...


class OpenAIEmbedder:
    """Embeddings via une API compatible OpenAI (OpenAI, Gemini, Mistral, Ollama…)."""

    def __init__(self, client, model: str):
        self.client = client
        self.model = model
        self.name = model

    def embed(self, texts: list[str]) -> np.ndarray:
        vectors: list[list[float]] = []
        for i in range(0, len(texts), 64):
            resp = self.client.embeddings.create(model=self.model, input=texts[i : i + 64])
            vectors.extend(d.embedding for d in resp.data)
        return np.asarray(vectors, dtype=np.float32)


_TOKEN = re.compile(r"[a-zà-ÿ0-9]+")


def _tokens(text: str) -> list[str]:
    # Mots de 3 lettres et plus, avec une racinisation très simple (pluriels)
    words = [w for w in _TOKEN.findall(text.lower()) if len(w) > 2]
    return [w[:-1] if w.endswith(("s", "x")) and len(w) > 4 else w for w in words]


class LocalEmbedder:
    """Vecteurs lexicaux hachés (TF, log-scaled) : aucun appel réseau.

    Moins fin que de vrais embeddings, mais suffisant pour une démo hors ligne et pour les tests.
    """

    name = "local"

    def __init__(self, dims: int = 2048):
        self.dims = dims

    def embed(self, texts: list[str]) -> np.ndarray:
        out = np.zeros((len(texts), self.dims), dtype=np.float32)
        for row, text in enumerate(texts):
            for tok, count in Counter(_tokens(text)).items():
                idx = int(hashlib.md5(tok.encode()).hexdigest(), 16) % self.dims
                out[row, idx] += 1 + math.log(count)
        return out


def load_chunks(directory: Path, max_chars: int = 700) -> list[Chunk]:
    """Découpe chaque page de PDF en passages d'environ `max_chars` caractères."""
    chunks: list[Chunk] = []
    for pdf_path in sorted(directory.glob("*.pdf")):
        reader = PdfReader(pdf_path)
        for page_no, page in enumerate(reader.pages, start=1):
            lines = [l.strip() for l in (page.extract_text() or "").splitlines() if l.strip()]
            buf: list[str] = []
            for line in lines:
                if buf and sum(len(l) for l in buf) + len(line) > max_chars:
                    chunks.append(Chunk(pdf_path.name, page_no, " ".join(buf)))
                    buf = buf[-1:]  # léger chevauchement pour ne pas couper une idée
                buf.append(line)
            if buf:
                chunks.append(Chunk(pdf_path.name, page_no, " ".join(buf)))
    return chunks


class KnowledgeBase:
    def __init__(self, chunks: list[Chunk], embedder: Embedder, vectors: np.ndarray):
        self.chunks = chunks
        self.embedder = embedder
        self.vectors = _normalize(vectors)

    @classmethod
    def build(cls, directory: Path, embedder: Embedder, cache_dir: Path | None = None) -> "KnowledgeBase":
        chunks = load_chunks(directory)
        if not chunks:
            raise ValueError(f"Aucun PDF exploitable dans {directory}")
        texts = [c.text for c in chunks]

        cache_file = None
        if cache_dir is not None:
            key = hashlib.sha256(json.dumps([embedder.name, texts]).encode()).hexdigest()[:16]
            cache_file = cache_dir / f"index-{key}.npy"
            if cache_file.exists():
                return cls(chunks, embedder, np.load(cache_file))

        vectors = embedder.embed(texts)
        if cache_file is not None:
            cache_dir.mkdir(parents=True, exist_ok=True)
            np.save(cache_file, vectors)
        return cls(chunks, embedder, vectors)

    def search(self, query: str, k: int = 3, min_score: float = 0.05) -> list[SearchHit]:
        q = _normalize(self.embedder.embed([query]))[0]
        scores = self.vectors @ q
        best = np.argsort(-scores)[:k]
        return [SearchHit(self.chunks[i], float(scores[i])) for i in best if scores[i] >= min_score]


def _normalize(m: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(m, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return m / norms
