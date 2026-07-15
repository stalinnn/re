#!/usr/bin/env python3
"""
C2.1 — End-to-end Poincaré training for compression budget allocation.

Key difference from Holo-RAG:
  - Holo-RAG trains on graph structure (edge co-occurrence)
  - We train on RELEVANCE labels (gold/non-gold per query)
  - This directly optimizes "relevant docs should be closer to query in
    Poincaré space" — which is exactly what compression budget needs.

Architecture:
  BGE-M3 (frozen) → Linear(1024, d_poincare) → ExpMap → Poincaré Ball

Loss:
  Contrastive margin in Poincaré space:
  L = max(0, d(q, g+) - d(q, g-) + margin)
  where g+ = gold supporting doc, g- = random non-gold distractor.

Training data:
  HotpotQA/2Wiki/MuSiQue all provide gold supporting doc labels.
  We use these as supervision — no graph needed.

Usage:
  python train_poincare_compression.py --dataset hotpotqa --epochs 20
  python train_poincare_compression.py --dataset all --epochs 20
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import Dataset, DataLoader

os.environ.setdefault("HF_HOME", "/root/autodl-tmp/huggingface_cache")
sys.path.insert(0, str(Path(__file__).parent.parent / "paper2_geometry" / "scripts"))
from dataset_adapter import load_dataset


# ============================================================
# Poincaré Ball Operations
# ============================================================

def poincare_distance(x: torch.Tensor, y: torch.Tensor, c: float = 1.0) -> torch.Tensor:
    """Poincaré ball distance, batched."""
    diff = x - y
    diff_sq = (diff * diff).sum(dim=-1)
    nx = (x * x).sum(dim=-1)
    ny = (y * y).sum(dim=-1)
    denom = (1 - nx) * (1 - ny) + 1e-8
    arg = 1 + 2 * diff_sq / denom
    return (1.0 / (c ** 0.5)) * torch.acosh(arg.clamp(min=1.0 + 1e-7))


def exp_map_zero(v: torch.Tensor, c: float = 1.0) -> torch.Tensor:
    """Exponential map from origin of Poincaré ball."""
    v_norm = v.norm(dim=-1, keepdim=True).clamp(min=1e-8)
    return torch.tanh((c ** 0.5) * v_norm / 2) * v / (v_norm * (c ** 0.5))


def project_to_ball(x: torch.Tensor, max_norm: float = 0.95) -> torch.Tensor:
    """Project points to stay within the Poincaré ball."""
    norm = x.norm(dim=-1, keepdim=True)
    return torch.where(norm > max_norm, x * max_norm / norm, x)


# ============================================================
# Model
# ============================================================

class PoincareProjector(nn.Module):
    """Project BGE-M3 embeddings into Poincaré ball for compression."""

    def __init__(self, input_dim: int = 1024, poincare_dim: int = 32, c: float = 1.0):
        super().__init__()
        self.c = c
        self.projector = nn.Sequential(
            nn.Linear(input_dim, 256),
            nn.GELU(),
            nn.Linear(256, poincare_dim),
        )

    def forward(self, emb: torch.Tensor) -> torch.Tensor:
        """Map BGE-M3 embedding to Poincaré ball point."""
        v = self.projector(emb)
        p = exp_map_zero(v, self.c)
        return project_to_ball(p)


# ============================================================
# Dataset
# ============================================================

class CompressionContrastiveDataset(Dataset):
    """Each sample: (query_emb, gold_doc_emb, neg_doc_emb)."""

    def __init__(self, records, q_embs, doc_embs, title2idx, n_negatives: int = 4):
        self.samples = []
        self.n_negatives = n_negatives

        for i, rec in enumerate(records):
            gold_set = set(rec.get("supporting_titles", []))
            cand_titles = [t for t, _ in rec["context"]]

            gold_idx = [title2idx[t] for t in cand_titles if t in gold_set and t in title2idx]
            neg_idx = [title2idx[t] for t in cand_titles if t not in gold_set and t in title2idx]

            if not gold_idx or not neg_idx:
                continue

            for gi in gold_idx:
                self.samples.append((i, gi, neg_idx))

        self.q_embs = torch.tensor(q_embs, dtype=torch.float32)
        self.doc_embs = torch.tensor(doc_embs, dtype=torch.float32)

    def __len__(self):
        return len(self.samples)

    def __getitem__(self, idx):
        qi, gi, neg_pool = self.samples[idx]
        # Random negative sampling — always return exactly n_negatives (with replacement if needed)
        neg_indices = np.random.choice(neg_pool, size=self.n_negatives, replace=True)
        return self.q_embs[qi], self.doc_embs[gi], self.doc_embs[neg_indices]


def collate_fn(batch):
    q_embs = torch.stack([b[0] for b in batch])
    pos_embs = torch.stack([b[1] for b in batch])
    neg_embs = torch.stack([b[2] for b in batch])
    return q_embs, pos_embs, neg_embs


# ============================================================
# Training
# ============================================================

def train_epoch(model, loader, optimizer, margin: float = 1.0, c: float = 1.0):
    model.train()
    total_loss = 0
    n_batches = 0

    for q_emb, pos_emb, neg_embs in loader:
        q_emb = q_emb.cuda()
        pos_emb = pos_emb.cuda()
        neg_embs = neg_embs.cuda()

        # Project all to Poincaré ball
        q_p = model(q_emb)                    # (B, d)
        pos_p = model(pos_emb)                # (B, d)
        B, N, D = neg_embs.shape
        neg_p = model(neg_embs.view(B * N, -1)).view(B, N, -1)  # (B, N, d)

        # Distances
        d_pos = poincare_distance(q_p, pos_p, c)          # (B,)
        d_neg = poincare_distance(
            q_p.unsqueeze(1).expand_as(neg_p),
            neg_p, c
        )  # (B, N)

        # Contrastive loss: d(q, pos) should be < d(q, neg) by margin
        loss = torch.relu(d_pos.unsqueeze(1) - d_neg + margin).mean()

        optimizer.zero_grad()
        loss.backward()
        nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        optimizer.step()

        total_loss += loss.item()
        n_batches += 1

    return total_loss / max(n_batches, 1)


@torch.no_grad()
def evaluate(model, records, q_embs_t, doc_embs_t, title2idx, c: float = 1.0):
    """Evaluate: what fraction of queries have gold docs closer than non-gold."""
    model.eval()
    q_p = model(q_embs_t.cuda())
    d_p = model(doc_embs_t.cuda())

    correct = 0
    total = 0
    avg_margin = 0

    for i, rec in enumerate(records):
        gold_set = set(rec.get("supporting_titles", []))
        cand_titles = [t for t, _ in rec["context"]]
        gold_idx = [title2idx[t] for t in cand_titles if t in gold_set and t in title2idx]
        neg_idx = [title2idx[t] for t in cand_titles if t not in gold_set and t in title2idx]

        if not gold_idx or not neg_idx:
            continue

        qi = q_p[i:i+1]  # (1, d)
        d_gold = poincare_distance(qi.expand(len(gold_idx), -1), d_p[gold_idx], c).mean()
        d_neg = poincare_distance(qi.expand(len(neg_idx), -1), d_p[neg_idx], c).mean()

        if d_gold < d_neg:
            correct += 1
        avg_margin += (d_neg - d_gold).item()
        total += 1

    return correct / max(total, 1), avg_margin / max(total, 1)


# ============================================================
# Main
# ============================================================

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", choices=["hotpotqa", "2wiki", "musique", "all"], default="all")
    ap.add_argument("--epochs", type=int, default=30)
    ap.add_argument("--batch-size", type=int, default=128)
    ap.add_argument("--lr", type=float, default=1e-3)
    ap.add_argument("--margin", type=float, default=1.0)
    ap.add_argument("--poincare-dim", type=int, default=32)
    ap.add_argument("--n-negatives", type=int, default=4)
    ap.add_argument("--out-dir", type=str, default=None)
    args = ap.parse_args()

    HERE = Path(__file__).parent
    out_dir = Path(args.out_dir) if args.out_dir else HERE / "trained_coords"
    out_dir.mkdir(parents=True, exist_ok=True)

    datasets = ["hotpotqa", "2wiki", "musique"] if args.dataset == "all" else [args.dataset]

    # Load BGE-M3 for encoding
    from sentence_transformers import SentenceTransformer
    print("loading BGE-M3...")
    encoder = SentenceTransformer("BAAI/bge-m3", device="cuda",
        cache_folder="/root/autodl-tmp/huggingface_cache/hub")

    for ds_name in datasets:
        print(f"\n{'='*60}")
        print(f"TRAINING: {ds_name}")
        print("=" * 60)

        records = load_dataset(ds_name, num_queries=2000)
        print(f"  {len(records)} queries")

        # Collect unique docs + encode
        title_to_text = {}
        for r in records:
            for t, x in r["context"]:
                if t not in title_to_text:
                    title_to_text[t] = x
        titles = sorted(title_to_text.keys())
        title2idx = {t: i for i, t in enumerate(titles)}
        print(f"  {len(titles)} unique docs")

        print("  encoding queries + docs...")
        t0 = time.time()
        q_embs = encoder.encode(
            [r["question"] for r in records],
            batch_size=128, show_progress_bar=False, convert_to_numpy=True
        )
        doc_embs = encoder.encode(
            [title_to_text[t] for t in titles],
            batch_size=128, show_progress_bar=False, convert_to_numpy=True
        )
        print(f"  encoded in {time.time()-t0:.1f}s")

        # Build dataset
        dataset = CompressionContrastiveDataset(
            records, q_embs, doc_embs, title2idx, n_negatives=args.n_negatives
        )
        print(f"  {len(dataset)} training pairs")
        loader = DataLoader(dataset, batch_size=args.batch_size, shuffle=True,
                           collate_fn=collate_fn, num_workers=0, drop_last=True)

        # Model
        input_dim = q_embs.shape[1]
        model = PoincareProjector(input_dim, args.poincare_dim, c=1.0).cuda()
        optimizer = optim.Adam(model.parameters(), lr=args.lr)
        scheduler = optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=args.epochs)

        q_embs_t = torch.tensor(q_embs, dtype=torch.float32)
        doc_embs_t = torch.tensor(doc_embs, dtype=torch.float32)

        # Train
        best_acc = 0
        for epoch in range(args.epochs):
            loss = train_epoch(model, loader, optimizer, margin=args.margin)
            scheduler.step()
            acc, margin_val = evaluate(model, records, q_embs_t, doc_embs_t, title2idx)

            if (epoch + 1) % 5 == 0 or epoch == 0:
                print(f"  epoch {epoch+1:>2d}: loss={loss:.4f}  "
                      f"gold_closer={acc:.3f}  avg_margin={margin_val:.3f}")

            if acc > best_acc:
                best_acc = acc
                # Save best model + projected coords
                torch.save(model.state_dict(), out_dir / f"{ds_name}_model.pt")

        # Final: project all docs + queries and save
        model.eval()
        with torch.no_grad():
            q_coords = model(q_embs_t.cuda()).cpu().numpy()
            doc_coords = model(doc_embs_t.cuda()).cpu().numpy()

        np.savez(
            out_dir / f"{ds_name}_coords.npz",
            q_coords=q_coords,
            doc_coords=doc_coords,
            titles=np.array(titles),
            q_texts=[r["question"] for r in records],
        )
        print(f"  DONE: best gold_closer={best_acc:.3f}")
        print(f"  saved to {out_dir / f'{ds_name}_coords.npz'}")

    del encoder
    torch.cuda.empty_cache()
    print("\n\nALL DONE.")


if __name__ == "__main__":
    main()
