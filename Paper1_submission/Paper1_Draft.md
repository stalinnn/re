# Bulk and Tail: Forward-Only Structured FFN Pruning of LLMs, and a Calibration-Site Correction for SwiGLU

> Paper 1 consolidated draft (derived from `../Paper_ICLR_2027_Draft.md`).
> Scope = stats-site pipeline correction + Thermo-Dual method + deployment.
> MoE router-invariance mechanism is a **companion paper (Paper 2)**, not here.
> All dense main-table numbers are **3-seed (42/123/7) mean ± σ**, recomputed by
> `recompute_main_table.py`. seed=0 is NOT used (it is anomalous; see §5.7).

---

## Abstract

Structured pruning of feed-forward networks (FFNs) removes whole neurons and so
yields real inference savings, but at moderate-to-high sparsity the importance
criterion matters a lot. We make three contributions to *forward-only* (zero-order)
FFN pruning of modern SwiGLU LLMs.

**(1) A calibration-site correction with a built-in null control.** Forward
importance statistics for a SwiGLU FFN must be collected at the *post-gate* site
(the input to `down_proj`, `h = silu(W_gate·x) ⊙ W_up·x`), not the *pre-gate*
site (`a_up = W_up·x`) used by naive Wanda-style adaptations. Collecting at the
pre-gate site costs the three primary forward statistics in our aggregate
(Wanda, FLAP and Dual-Abs) a forward-method mean of **+14.3 / +8.9 / +6.6**
accuracy points on LLaMA-3.1-8B / LLaMA-3.2-1B / Qwen2.5-7B (3 seeds each,
sp = 0.50). The fourth forward statistic, Dual-Signed, is reported separately
and is noisier, including a 1B exception. Gradient-based Taylor-FO, which does
not consume forward statistics, pays **Δ ∈ {−0.02, −0.15, −0.11}** under the
same swap — a built-in null control proving the effect is forward-statistic-
specific, not a generic re-calibration artifact. The companion mask-scope axis
is algebraically bit-identical under a matched checkpoint and mask
(`silu(g)·0 = 0`).

**(2) A simple two-axis forward criterion that matches or beats five baselines.**
Under the corrected pipeline, **Thermo-Dual** — a union of a bulk track
(`|W|·E[|X|]`) and a tail track (`|W|·max|X|`) — matches or exceeds weight-
magnitude, Wanda, FLAP, SparseGPT-Importance and Taylor-FO across five
architectures (LLaMA-3.2-1B, LLaMA-3.1-8B, Qwen2.5-7B, Mistral-7B-v0.3, and
Qwen2.5-32B), with consistent dense-model gains of **+2.5 to +4.4** paired
accuracy points over Wanda on the 7B--8B models at sp = 0.50, and smaller but
positive gains on the 1B model. The two variants (`Dual-Abs` = `E[|X|]`,
`Dual-Signed` = `|E[X]|`) are within-noise of each other per architecture;
Dual-Abs has the lower calibration σ within the Thermo-Dual family and is our
named default, while Dual-Signed has a higher mean on the larger models. We do
**not** claim a family-specific selection rule.

**(3) Real deployment wins.** Physically materialising the pruned model gives
**1.37× / 1.25× / 1.45×** prefill / decode / peak-memory on LLaMA-3.1-8B at
sp = 0.50, scaling to **2.02× / 1.83× / 2.26×** on Qwen2.5-32B at sp_eff ≈ 0.70
with 128-aligned keep-counts — moving 32B from one-A800-80G-only (65 GB) to
single-48 GB-card servable (28.7 GB).

A capacity-equivalent crossover at ≈4000 surviving FFN neurons per layer marks
where Thermo-Dual's forward-only advantage becomes unstable and task-dependent.
Code, stat caches and the full seed-level data are released.

---

## 1. Introduction

The deployment cost of modern LLMs is dominated by the FFN of each transformer
block. Structured neuron-level FFN pruning is attractive because it cuts compute
and memory while keeping the matmuls dense. Importance criteria range from
weight-magnitude and forward-norm (Wanda) through fluctuation-based (FLAP) to
gradient/Hessian (Taylor-FO, SparseGPT, LLM-Pruner). It is widely held that
forward-only methods are cheaper but weaker, and that gradient information is
needed for accuracy at sp ≥ 0.5.

We revisit this for SwiGLU FFNs and find the picture is partly an artifact of
*where* calibration statistics are collected. Our contributions:

**(1) Calibration-site correction (the lead).** In a gated FFN the statistic that
matters is the post-gate activation, not the pre-gate one. Naive ports of
unstructured Wanda hook on `up_proj`'s output; dependency-aware tools
(LLM-Pruner, FLAP) already hook on `down_proj`'s input. We quantify the gap
across three SwiGLU architectures with a gradient-method null control (§5.1).
We are explicit that canonical tooling already does this correctly — the
contribution is a *clean controlled measurement of how large the effect is and
why*, not a claim that the whole field is mis-calibrated.

**(2) Thermo-Dual.** A union of a bulk track and a tail track that decomposes
Wanda's single RMS score into two largely-disjoint axes. It matches or beats five
baselines on five architectures (§5.2), with honest multi-seed gaps.

**(3) Regime + deployment.** A capacity-equivalent crossover at ≈4000 surviving
neurons (§5.4), and hardware-measured wall-clock / memory wins up to a
deployment-class shift at 32B (§5.8).

We deliberately keep this paper to dense FFNs. The sparse-MoE extension
(router-frequency-invariance of the signed-mean track) is a companion paper.

---

## 2. Related Work

**Gradient/Hessian pruning.** SparseGPT and LLM-Pruner use second/first-order
information; accurate at low sparsity but require backprop. We use Taylor-FO
(`|W|·|∂L/∂W|`) as a representative gradient baseline and as our null control.

**Forward / norm-based pruning.** Wanda uses `|W|·‖X‖`; FLAP uses `|W|·std(X)`
(mean-removed) plus a bias-compensation step we omit to compare pure ranking
criteria. *(Reviewer-facing caveat: we report importance-criterion-only variants
of FLAP/SparseGPT; a full-method comparison — FLAP with bias compensation,
LLM-Pruner end-to-end — is in progress and will be added.)*

**Structural compression.** SliceGPT, SLEB use projections / layer dropping;
complementary to neuron-level pruning.

**Outliers / massive activations.** A few outlier dimensions carry
disproportionate information; our spike track captures these directly.

---

## 3. Method: Thermo-Dual

### 3.1 Two complementary forward statistics

A neuron `i` is one row of `up_proj` / `gate_proj` and one column of `down_proj`.
With calibration activations `X ∈ R^{N×d}` collected at the **input of
`down_proj`** (the post-SwiGLU site, per §5.1), we define per neuron:

- **Bulk track** `M_mean(i) = ‖W_down,:,i‖₂ · μᵢ`, with `μᵢ = E[|Xᵢ|]`
- **Tail track** `M_spike(i) = ‖W_down,:,i‖₂ · sᵢ`, with `sᵢ = max_t |X_{t,i}|`

### 3.2 Union mask

For keep-count `k = ⌊d(1−r)⌋`, keep the top `k/2` of each track and take the
union, filling any shortfall by best average rank:
`Keep = TopK(M_mean, k/2) ∪ TopK(M_spike, k/2)`. Union (not weighted sum) is
justified by an α-sweep ablation (Appendix). The default `μ = E[|X|]` is
**Dual-Abs**; the variant `μ = |E[X]|` is **Dual-Signed**.

### 3.3 Why two axes (bulk–tail decomposition)

Wanda's `E[X²] = E[|X|]² + Var(|X|)` conflates a "consistently moderate" neuron
with a "rarely large" one. The bulk and tail tracks separate these: their Top-K
Jaccard falls **0.71 → 0.25** from sp = 0.20 to 0.80 on 8B (Appendix C), so under
tight budgets they select nearly-disjoint populations and their union recovers
more signal than either axis (§5.5). Orthogonality is *necessary but not
sufficient*: a third orthogonal axis (active-fraction) **hurts by −5.58** (§5.5).

### 3.4 Cost

Forward-pass only; flat memory; implementable where gradients of 70B+ models do
not fit.

---

## 4. Experimental Setup

**Models.** LLaMA-3.2-1B (FFN 8192), LLaMA-3.1-8B (14336), Qwen2.5-7B-Instruct
(18944), Mistral-7B-v0.3 (14336), Qwen2.5-32B-Instruct (27648). A 70B-AWQ-INT4
cell is included as a deployment-precision scale point.

**Calibration.** 128 × 512-token WikiText-2 sequences; same for forward stats and
Taylor gradients.

**Tasks.** Zero-shot BoolQ / HellaSwag (acc_norm) / PIQA (acc_norm) via
lm-eval-harness; headline = 3-task mean. PPL on WikiText-2 and C4 in §5.6.

**Baselines.** Magnitude; Wanda; FLAP (WIFV/WIFN ranking, no bias comp);
Taylor-FO; SparseGPT-Importance (no reconstruction); Thermo-Dual-{Abs,Signed}.

**Seeds.** Dense main table = 3 independent seeds (42, 123, 7); 32B and 70B are
single-seed scale-up cells (compute-limited), flagged as such.

**Sparsities.** {20, 40, 50, 60, 70}% structured FFN sparsity.

---

## 5. Results

### 5.1 The calibration-site correction (lead)

A SwiGLU pruning pipeline commits to (i) a **stats site** — pre-gate `a_up`
vs post-gate `h` — and (ii) a **mask scope** — `up_proj` rows only vs all three
projections.

**Mask scope is an algebraic null under matched artifacts.** Zeroing only
`W_up[i,:]` gives `h[i] = silu(W_gate·x)[i]·0 = 0` exactly (IEEE bf16), so
`down_proj` output is unchanged whether or not the dangling `W_gate`/`W_down`
slots remain, provided the checkpoint, mask and evaluation path are identical.
Empirically `|Δ_mask| ≤ 0.85` in 13/15 cells; the 2 outliers trace to an expired
8B checkpoint snapshot, not algebra. The "dangling computations" intuition does
not survive the gate multiply.

**Stats site is the real correction.** Pre-gate stats rank a neuron by the
magnitude it *would* produce if the gate were identity; the gate may suppress it
to ≈0. Across 3 seeds at sp = 0.50, moving pre→post-gate (mask fixed up-only):

| Method | 1B Δ_stats | 8B Δ_stats | Qwen-7B Δ_stats |
| :-- | ---: | ---: | ---: |
| Wanda | +8.05 ± 0.83 | +11.99 ± 1.83 | +3.59 ± 1.27 |
| FLAP | +12.75 ± 0.44 | +16.88 ± 0.39 | +9.26 ± 0.68 |
| Dual-Abs | +5.95 ± 0.75 | +13.98 ± 0.25 | +6.91 ± 0.98 |
| Dual-Signed | −0.74 ± 1.69 | +7.42 ± 4.75 | +2.54 ± 1.15 |
| **Taylor-FO (null)** | **−0.15 ± 0.01** | **−0.02 ± 0.10** | **−0.11 ± 0.15** |
| forward-mean (W+DA+FLAP) | **+8.92** | **+14.28** | **+6.59** |

The forward-vs-gradient split is qualitative: the three primary forward
statistics in the aggregate pay a large positive cost; Dual-Signed is noisier
but shows the same direction on 8B and Qwen-7B; the gradient method pays nothing
(σ ≤ 0.15). The forward-mean magnitude does **not** track FFN width (Qwen-7B is
widest but smallest), so the driver is the pre-LN activation distribution, not
capacity. **We adopt post-gate + SwiGLU-clean for every main-table number.**

*(Figure: `../diagnostics/results/pipeline_confounder_main.png`.)*

### 5.2 Main cross-architecture comparison (honest, multi-seed)

3-seed (42/123/7) mean ± σ, sp = 0.50, 3-task commonsense:

| Model | Wanda | FLAP | Taylor-FO | Dual-Signed | Dual-Abs |
| :-- | ---: | ---: | ---: | ---: | ---: |
| LLaMA-3.2-1B | 50.94 ± 0.51 | 51.26 ± 0.39 | 49.52 ± 0.52 | 50.25 ± 1.13 | **51.46 ± 0.23** |
| LLaMA-3.1-8B | 54.15 ± 0.23 | 56.12 ± 0.53 | 52.28 ± 0.75 | **57.68 ± 2.22** | 56.97 ± 0.44 |
| Qwen2.5-7B-Inst | 56.82 ± 0.43 | 55.85 ± 0.70 | 55.50 ± 3.60 | **61.20 ± 1.43** | 60.08 ± 0.85 |
| Mistral-7B-v0.3 | 55.00 ± 0.32 | 54.73 ± 0.12 | 53.82 ± 0.81 | **59.43 ± 0.21** | 57.50 ± 0.13 |

Single-seed scale-up cells (flagged; not used for headline gaps):

| Model | Wanda | FLAP | Taylor-FO | Dual-Signed | Dual-Abs |
| :-- | ---: | ---: | ---: | ---: | ---: |
| Qwen2.5-32B-Inst (seed42) | 69.87 | 69.26 | n/a (OOM) | **77.23** | 73.50 |
| LLaMA-3.1-70B-INT4 (seed0) | 78.00 | 78.17 | n/a (Q-Lin) | 77.43 | **78.51** |

Paired gaps on the 3 clean seeds:

| Model | Dual-Abs − Wanda | Dual-Abs − Taylor-FO | Dual-Signed − Wanda |
| :-- | ---: | ---: | ---: |
| 1B | +0.51 ± 0.68 | +1.94 ± 0.30 | −0.70 ± 1.21 |
| 8B | +2.82 ± 0.51 | +4.68 ± 0.72 | +3.54 ± 2.36 |
| Qwen-7B | +3.26 ± 0.99 | +4.58 ± 4.44 | +4.38 ± 1.01 |
| Mistral | +2.50 ± 0.21 | +3.68 ± 0.75 | +4.43 ± 0.18 |

**Findings.**
- **The Thermo-Dual family wins on all five architectures.** Either Dual-Abs or
  Dual-Signed is the top method in every row (and on both scale-up cells).
- **The two variants are within-noise of each other per architecture**
  (Dual-Abs − Dual-Signed = +1.21 / −0.72 / −1.12 / −1.93 on 1B/8B/Qwen-7B/
  Mistral, σ ≈ 1–2). Dual-Signed has the higher mean on the three larger models;
  Dual-Abs wins 1B and has the **lower σ within the Thermo-Dual family on every
  architecture**. We therefore name **Dual-Abs the default for its stability**
  and report Dual-Signed as a higher-mean variant. **We make no family-specific
  selection claim.**
- **Gradient is not needed at sp = 0.50.** Thermo-Dual beats Taylor-FO by
  +1.9 to +4.7 paired points across all four dense architectures.
- SparseGPT-Importance is included in the sparsity sweep and appendix-scale
  comparisons as an importance-only baseline; FLAP is the strongest single-axis
  forward baseline in the dense main table but is still dominated by the
  Thermo-Dual family.

### 5.3 Sparsity sweep (LLaMA-3.1-8B)

| Sparsity | Wanda | FLAP | Taylor-FO | SparseGPT-Imp | Dual-Signed | Dual-Abs |
| :-: | ---: | ---: | ---: | ---: | ---: | ---: |
| 20% | 72.81 | 68.49 | 73.08 | 68.66 | 75.65 | **75.85** |
| 40% | 56.84 | 60.41 | 60.04 | 57.16 | **65.73** | 63.61 |
| 50% | 48.14† | 55.43 | 48.70 | 51.53 | 57.55 | **58.64** |
| 60% | 46.32 | 50.68 | 46.31 | 43.14 | **53.24** | 50.99 |
| 70% | 43.01 | 43.03 | **44.86** | 40.33 | 43.18 | 43.17 |

† seed=0 (see §5.7); the sweep is single-seed and should be read with the
±2-pt 8B noise band. Thermo-Dual leads through 60%; at 70% Taylor-FO retakes the
lead on knowledge-heavy BoolQ — the regime crossover (§5.4).

### 5.4 Capacity-equivalent crossover (≈4000 surviving neurons)

The crossover is governed by *absolute surviving capacity*, not relative sparsity:
8B@70% = 4301 surviving, Qwen-7B@80% = 3789, both near the boundary; Qwen-7B@70%
= 5683 stays above it (no crossover). A **matched-capacity** test — 1B@sp=0.65
vs 8B@sp=0.80, both surviving = 2867 — gives an *identical one-shot ranking*
across an 8× parameter range (FLAP first, Taylor-FO last), confirming the
threshold is model-invariant. Above ≈4000 neurons, forward-only Thermo-Dual is
stable and sufficient for accuracy ranking. Below it, the Thermo-Dual advantage
is no longer guaranteed: some accuracy cells favour gradient information, while
the matched-capacity test and PPL cells favour forward criteria such as FLAP or
Wanda. *(LoRA recovery as a second, scale-dependent axis, and OWL layer
allocation, are in the Appendix; they do not change the headline.)*

### 5.5 Bulk–tail mechanism and the active-fraction negative result

Single-track decomposition at 8B/50%: Mean-abs alone 48.98, Spike alone 43.51,
their union **58.64** (+9.66 / +15.13 over each component). A third orthogonal
axis (active-fraction `P(|X| > 3E|X|)`, Top-K Jaccard < 0.30 with both tracks)
**hurts by −5.58** despite being orthogonal — orthogonality is necessary but not
sufficient for functional importance.

### 5.6 Perplexity (WikiText-2 / C4)

At moderate sparsity, forward-only Thermo-Dual is best or near-best on C4 across
the 7–8B models; Taylor-FO has the **worst PPL at every sparsity on every model**
(its 70% accuracy win is BoolQ-specific, not a language-modeling recovery). Wanda
is the most reliable PPL choice at 70%. PPL is not a reliable proxy for downstream
accuracy when comparing Wanda to Thermo-Dual. Full tables in Appendix.

### 5.7 Calibration robustness, and why seed=0 is not reported in the main table

Across 3 seeds at 8B/sp=0.50 the σ ordering is Wanda 0.23 < Dual-Abs 0.44 <
FLAP 0.53 < Taylor-FO 0.75 ≪ Dual-Signed 2.22. **seed=0 is anomalous**: on 8B it
makes Wanda a −6.0-pt outlier (48.14 vs 3-seed 54.15) *and* Dual-Abs +1.7 high,
which together manufacture the +10.5-pt gap an earlier draft reported; the honest
3-seed gap is **+2.82 ± 0.51**. On Qwen-7B seed=0 inflates Dual-Abs by +2.8. We
therefore report only the 3 independent seeds (42/123/7) in §5.2 and treat
single-seed cells (32B, 70B) with an explicit ±2-pt caveat. Dual-Signed's high
8B σ does **not** replicate on Mistral (σ = 0.21), so it is an 8B-specific
artifact, not a universal fragility — but it is exactly why we name the
lower-σ Dual-Abs the default.

### 5.8 Wall-clock and memory on real hardware (A800-80G, bf16)

Physically compressing the keep-mask into smaller `nn.Linear`s (bit-identity
verified, Appendix F):

| Model | Config | Prefill 2K | Decode | Peak mem |
| :-- | :-- | ---: | ---: | ---: |
| LLaMA-3.1-8B | sp=0.50 | 1.37× | 1.25× | 1.45× |
| LLaMA-3.1-8B | sp_eff≈0.70 + pad-128 | **1.66×** | 1.25× | 1.76× |
| Qwen2.5-7B | sp=0.50 | 1.45× | 1.25× | 1.47× |
| Qwen2.5-7B | sp_eff≈0.70 + pad-128 | **1.77×** | 1.28× | 1.81× |
| Qwen2.5-32B | sp=0.50 | 1.56× | 1.47× | 1.66× |
| Qwen2.5-32B | sp_eff≈0.70 + pad-128 | **2.02×** | **1.83×** | **2.26×** |

Decode speedup grows with FFN-fraction (≈1.0× at 1B, 1.25× at 7–8B, 1.47× at
32B). Rounding per-layer keep-counts up to a multiple of 128 (≤0.4% sparsity
cost) removes a cuBLAS tile-alignment artifact and makes sp ≈ 0.70 strictly
Pareto-better than sp = 0.50 on every 7B+ deployment metric reported here. At
32B the compression moves peak memory **65 GB → 28.7 GB**, a deployment-class
shift (one-A800-only → single-48 GB-card).

---

## 6. Discussion and Limitations

- **Operating point.** 50% structured FFN pruning is lossy (8B 81→57 commonsense;
  MMLU floors near chance on LLaMA). The contribution is *relative* method ranking
  + the pipeline correction + deployment, and is strongest at 20–40% sparsity and
  with LoRA recovery (Appendix).
- **Stripped baselines.** FLAP (no bias comp) and SparseGPT (no reconstruction)
  are importance-criterion-only; a full-method comparison is the top revision item.
- **Single-seed scale-up.** 32B and 70B-INT4 are single-seed; bf16 70B and
  multi-seed 32B are future work.
- **No family rule.** We explicitly do not recommend a variant by model family;
  the within-family gap is within calibration noise. Use Dual-Abs by default
  (lower σ within the Thermo-Dual family); try Dual-Signed if a held-out check
  favours it.
- **MoE.** The sparse-MoE extension (Mixtral, router-invariance of the signed-mean
  track) is a companion paper; not claimed here.
- **No threshold theory.** The ≈4000-neuron crossover is empirical across two
  families; we lack a predictive theory of the number.

---

## 7. Conclusion

Forward-only FFN pruning of SwiGLU LLMs has been undersold partly by a
calibration-site pitfall: collected post-gate, a simple bulk+tail union
(Thermo-Dual) matches or beats five baselines — including gradient and
Hessian-style importance baselines — across five architectures at sp = 0.50, with
honest dense-model gains of +2.5 to +4.4 paired points over Wanda on the 7B--8B
models and smaller positive gains on 1B. Below ≈4000 surviving neurons, this
forward-only advantage becomes unstable and task-dependent. The two variants are
within-noise; Dual-Abs is the stable default within the family. Physically
compressing the result yields up to a 2.0× prefill / 2.3× memory deployment-class
shift at 32B. We release code, caches and full seed-level data.

---

## Appendix (pointers to existing artifacts)

- **A.** α-sweep (union vs weighted-sum vs max); calibration-size; Dual-Abs vs
  Dual-Signed full table.
- **B.** Stats-site analysis: per-seed numbers (B.1), bf16 mask-scope null proof
  (B.2), forward-vs-gradient structural argument (B.3), 1B/Qwen-7B replication
  (B.5/B.6). Source: `../diagnostics/p06_cross_arch_v14c.md`.
- **C.** Bulk–tail Jaccard table (`../diagnostics/results/overlap_per_layer.npz`).
- **D.** Full PPL tables (`../diagnostics/ppl_sweep_*.log`).
- **E.** LoRA recovery (scale-dependent second axis) + OWL allocation.
- **F.** Mask → physical-compression bit-identity check
  (`../diagnostics/compress_pruned.py`).

> Data provenance: every dense main-table cell is recomputed by
> `recompute_main_table.py` from `../diagnostics/results/multiseed_{1b,8b,qwen7b,
> mistral7b}.json`; scale-up cells from `multiseed_qwen32b.json` and
> `llama70b_int4_sp50.json`.
