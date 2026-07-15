#!/usr/bin/env python3
"""
Sentence-level HyperCompress with proper BGE-M3 query embedding.

Improvements over the char-truncation prototype:
  1. Sentence-level extractive selection (not char cutoff)
  2. Sentences scored by cosine similarity to query embedding
  3. Budget allocated by hyperbolic distance (closer docs get more)
  4. Within each doc, top sentences by query-relevance fill the budget
  5. Docs ordered closest-first in output (relevance ordering)

This is the "real" implementation for the C2 paper experiment.
"""

from __future__ import annotations

import re
import numpy as np
from typing import Optional


def poincare_distance(x: np.ndarray, y: np.ndarray, c: float = 1.0) -> float:
    diff_sq = float(np.sum((x - y) ** 2))
    nx = float(np.sum(x ** 2))
    ny = float(np.sum(y ** 2))
    denom = (1 - nx) * (1 - ny)
    if denom <= 1e-10:
        return 50.0
    arg = 1.0 + 2.0 * diff_sq / denom
    return (1.0 / np.sqrt(c)) * float(np.arccosh(min(max(arg, 1.0), 1e6)))


def sentence_split(text: str) -> list[str]:
    """Split text into sentences. Handles common abbreviations."""
    sents = re.split(r'(?<=[.!?])\s+(?=[A-Z])', text.strip())
    return [s.strip() for s in sents if len(s.strip()) > 15]


def score_sentences(
    sents: list[str],
    q_emb: np.ndarray,
    sent_embs: np.ndarray,
) -> np.ndarray:
    """Score sentences by cosine similarity to query."""
    if len(sents) == 0 or sent_embs.shape[0] == 0:
        return np.array([])
    norms = np.linalg.norm(sent_embs, axis=1) * np.linalg.norm(q_emb) + 1e-9
    scores = sent_embs @ q_emb / norms
    return scores


class SentenceLevelHyperCompressor:
    """Compress multi-doc context using hyperbolic distance + sentence scoring."""

    def __init__(
        self,
        holo_coords: np.ndarray,
        title2idx: dict[str, int],
        encoder,  # SentenceTransformer or compatible
        c: float = 1.0,
    ):
        self.holo_coords = holo_coords
        self.title2idx = title2idx
        self.encoder = encoder
        self.c = c

    def project_query(
        self, q_emb: np.ndarray, cand_embs: np.ndarray, cand_titles: list[str]
    ) -> np.ndarray:
        """Project query into Poincaré space via top-3 cosine-nearest docs."""
        sims = cand_embs @ q_emb / (
            np.linalg.norm(cand_embs, axis=1) * np.linalg.norm(q_emb) + 1e-9
        )
        top_k = min(3, len(cand_titles))
        top_idx = np.argsort(sims)[-top_k:]
        weights = np.exp(sims[top_idx] - sims[top_idx].max())
        weights /= weights.sum() + 1e-9

        q_coord = np.zeros_like(self.holo_coords[0])
        for idx, w in zip(top_idx, weights):
            t = cand_titles[idx]
            if t in self.title2idx:
                q_coord += w * self.holo_coords[self.title2idx[t]]
        norm = np.linalg.norm(q_coord)
        if norm >= 0.99:
            q_coord = q_coord * 0.98 / norm
        return q_coord

    def compress(
        self,
        titles: list[str],
        texts: list[str],
        q_emb: np.ndarray,
        cand_embs: np.ndarray,
        target_ratio: float = 0.3,
        min_sents_per_doc: int = 1,
    ) -> str:
        """Compress documents using hyperbolic budget + sentence scoring.

        Returns compressed context string with docs ordered by relevance.
        """
        if not titles:
            return ""

        # 1. Project query into Poincaré space.
        q_coord = self.project_query(q_emb, cand_embs, titles)

        # 2. Compute hyperbolic distance from query to each doc.
        distances = []
        for t in titles:
            if t in self.title2idx:
                d = poincare_distance(
                    q_coord, self.holo_coords[self.title2idx[t]], self.c
                )
            else:
                d = 10.0
            distances.append(d)

        # 3. Allocate sentence budget inversely proportional to distance.
        total_sents = sum(len(sentence_split(x)) for x in texts)
        target_sents = max(int(total_sents * target_ratio), len(titles))

        inv_dist = np.array([1.0 / (d + 0.1) for d in distances])
        raw_budgets = inv_dist / inv_dist.sum() * target_sents
        budgets = np.maximum(raw_budgets.astype(int), min_sents_per_doc)
        # Scale to hit target.
        if budgets.sum() > 0:
            scale = target_sents / budgets.sum()
            budgets = np.maximum((budgets * scale).astype(int), min_sents_per_doc)

        # 4. For each doc, select top sentences by query relevance.
        doc_compressed = []
        for i, (title, text) in enumerate(zip(titles, texts)):
            sents = sentence_split(text)
            if not sents:
                doc_compressed.append((distances[i], f"[{title}]\n{text[:200]}"))
                continue

            budget = int(budgets[i])
            if budget >= len(sents):
                doc_compressed.append((distances[i], f"[{title}]\n{text}"))
                continue

            # Encode sentences and score by query similarity.
            sent_embs = self.encoder.encode(
                sents, batch_size=32, show_progress_bar=False, convert_to_numpy=True
            )
            scores = score_sentences(sents, q_emb, sent_embs)

            # Select top-budget sentences, preserve original order.
            top_indices = np.argsort(scores)[-budget:]
            top_indices_sorted = sorted(top_indices)
            selected = [sents[j] for j in top_indices_sorted]
            doc_compressed.append((distances[i], f"[{title}]\n{' '.join(selected)}"))

        # 5. Order by distance (closest first).
        doc_compressed.sort(key=lambda x: x[0])
        return "\n\n".join(text for _, text in doc_compressed)
