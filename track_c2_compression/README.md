# HyperCompress — Submission Package

**HyperCompress: Hyperbolic Distance as a Token Budget Prior for Long-Context Compression**

A two-stage prompt-compression method for multi-hop QA. A lightweight learned
Poincaré projector (270K params atop frozen BGE-M3) routes the token budget
across documents by hyperbolic distance, then sentences are selected within each
document by query-cosine similarity. +12.4 EM over LLMLingua-2 on HotpotQA;
near-lossless at up to 500-document / ~68K-token contexts; a self-supervised
variant (no gold labels) matches full supervision.

**Target venue:** ICLR (main conference)

---

## Package contents

```
track_c2_compression/
├── README.md                      ← this manifest
│
├── paper_draft/
│   ├── HyperCompress_English.md   ← CANONICAL paper (English)
│   ├── HyperCompress_Chinese.md   ← Chinese translation (kept in sync)
│   ├── section4_theory_formal.md  ← supplementary: full formal derivation of §4
│   ├── figures/                   ← figures referenced by the paper (PNG + PDF)
│   │   ├── fig1_main_results.{png,pdf}    (§3.2)
│   │   ├── fig2_cross_dataset.{png,pdf}   (§3.3)
│   │   ├── fig3_longctx_curve.{png,pdf}   (§3.4)
│   │   └── fig4_ablations.{png,pdf}       (§3.5)
│   └── _working_drafts/           ← superseded per-section drafts + stale outline
│                                     (NOT part of the submission; kept for history)
│
├── theory/
│   └── information_theoretic_argument.md  ← informal companion to the formal proof
│
├── hypercompress.py               ← method, prototype (cluster-centroid Poincaré)
├── hypercompress_v2.py            ← method, paper implementation (sentence-level)
├── train_poincare_compression.py ← train the Poincaré projector
├── c2_eval_harness.py            ← end-to-end QA evaluation (raw / llmlingua / hypercompress)
│
├── trained_coords/                ← trained projector checkpoints + cached coords
│   ├── {hotpotqa,2wiki,musique}_model.pt        (supervised projectors)
│   ├── {hotpotqa,2wiki,musique}_coords.npz      (cached Poincaré coords)
│   └── hotpotqa_selfsup_{model.pt,coords.npz}   (self-supervised, §3.7)
│
└── results/                       ← raw experiment outputs (JSON), mapped below
```

The canonical paper is **`paper_draft/HyperCompress_English.md`**; the Chinese
version is a synchronized translation. `_working_drafts/` holds the older
per-section drafts that the merged paper supersedes — they are retained only for
provenance and are not part of the submission.

---

## Results → paper mapping

Every table/figure in the paper is backed by a file in `results/`:

| Paper location | Result file(s) |
|---|---|
| §3.2 Table 1 (main, 500q) | `c2_paired_500q.json` (per-query + bootstrap); `eval_hotpotqa_{raw,llmlingua,hypercompress}.json`; `c2_vs_recomp.json` (RECOMP row); `c2_vs_llmlingua2.json` |
| §3.3 Table 2 / Fig 2 (cross-dataset, 1000q) | `c2_cross_dataset.json`, `c2_e2e_cross_dataset.json`, `c2_1000q_paired.json` |
| §3.4 Table 3a / Fig 3 (50 docs) | `c2_longctx_50docs.json` |
| §3.4 Table 3b (100 docs) | `c2_longctx_100docs.json` |
| §3.4 Table 3c (200 docs) | `c2_longctx_200docs.json` |
| §3.4 Table 3d (500 docs) | `c2_longctx_500docs.json` |
| §3.5 Fig 4 left (geometry ablation) | `c2_ablation_euc_vs_hyp.json`, `c2_cosine_routing_ablation.json` |
| §3.5 dim sweep + Fig 4 right (budget strategy) | `c2_ablations.json` |
| §3.6 LLM-agnostic (Qwen, 300q) | `c2_qwen_validation.json` |
| §3.7 self-supervised (LOO, 500q) | `c2_self_supervised_eval.json`, `c2_self_supervision_signal.npz` |
| §5.1 2Wiki neutrality / answer locality | `c2_locality_metrics_full.json`, `c2_locality_meta_predictor.json` |
| Auxiliary / early runs | `c2_gpu_500q.json`, `c2_proper_200q.json`, `c2_sent_fast_200q.json`, `c2_sentence_level_200q.json`, `c2_quality_longdoc.json` |

> **Note on sample sizes.** Different experiments use different query counts
> (100–1000) according to per-query inference cost; within each table all methods
> share the same query set, so within-table comparisons are exact while absolute
> EM may differ by 1–2 points across tables. See §3.1 "Evaluation-set sizes."

---

## Reproduce

**Dependencies:** `torch`, `geoopt`, `FlagEmbedding` (BGE-M3), `nltk`,
`scikit-learn`, `numpy`, `scipy`, plus `llmlingua` for the baseline. QA
evaluation calls an LLM API (DeepSeek by default).

```bash
# 1) Train the Poincaré projector (~2 min/dataset on one GPU)
python train_poincare_compression.py --dataset hotpotqa \
    --epochs 30 --batch-size 128 --lr 1e-3 --margin 1.0 \
    --poincare-dim 32 --n-negatives 4 --out-dir trained_coords

# 2) End-to-end QA evaluation (set the API key first)
export DEEPSEEK_API_KEY=sk-...
python c2_eval_harness.py --method all --dataset hotpotqa \
    --num-queries 500 --model deepseek-chat --concurrency 10 \
    --out-dir results
```

`c2_eval_harness.py --method {raw,llmlingua,hypercompress,all}` reproduces the
main comparison; `hypercompress_v2.py` is the sentence-level implementation used
for the reported numbers (`hypercompress.py` is the earlier centroid prototype).

---

## Status / remaining before upload

- [x] Full paper (EN + CN), abstract reflects strongest results
- [x] 17-entry reference list
- [x] All 4 figures embedded + referenced
- [x] Self-supervised / multi-LLM claims consistent across paper
- [x] Sample-size (N) note in §3.1
- [ ] **LaTeX/PDF**: only Markdown so far — needs conversion to the ICLR template
- [ ] Optional: align Chinese §5.3 / Related-Work long-context paragraph with English
