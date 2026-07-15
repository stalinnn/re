# §2 Method: HyperCompress

## 2.1 Problem Formulation

Given a query $q$ and $n$ candidate documents $\mathcal{D} = \{d_1,
\ldots, d_n\}$, a compression scheme must produce a condensed context
$\hat{C}$ of at most $B$ tokens that maximizes downstream QA accuracy.
Existing methods (LLMLingua-2, RECOMP) treat this as a token-selection
problem: which tokens to keep? We decompose it into two stages:

1. **Budget routing**: How many tokens should each document receive?
2. **Sentence selection**: Which sentences within each document best
   serve the query?

Stage 1 is where geometry enters. We learn a Poincaré projector that
maps queries and documents into hyperbolic space, then allocate budget
inversely proportional to Poincaré distance.

## 2.2 Poincaré Projector

We train a lightweight projector $f_\theta$ that maps BGE-M3 embeddings
(1024-dim) into a 32-dimensional Poincaré ball $\mathbb{B}^{32}$:

$$f_\theta(x) = \text{Proj}_{\mathbb{B}}(\exp_0^c(g_\theta(x)))$$

where $g_\theta$ is a two-layer MLP (1024 → 256 → 32 with GELU
activation), $\exp_0^c$ is the exponential map from the origin of the
Poincaré ball at curvature $c=1$, and $\text{Proj}_{\mathbb{B}}$
projects to $\|x\| < 0.95$ for numerical stability.

**Training objective**: Contrastive margin loss in Poincaré space:
$$\mathcal{L} = \frac{1}{|P|} \sum_{(q, d^+, d^-) \in P}
\max(0, d_{\mathbb{H}}(f_\theta(q), f_\theta(d^+)) -
d_{\mathbb{H}}(f_\theta(q), f_\theta(d^-)) + m)$$

where $d^+$ is a gold supporting document, $d^-$ is a random
distractor, and $m=1.0$ is the margin. Training uses 4 negatives per
positive, batch size 128, Adam with lr=1e-3 and cosine schedule, for
30 epochs (~2 minutes on a single GPU).

**Key design choice**: The BGE-M3 encoder is frozen. Only the 270K-
parameter projector is trained. This means HyperCompress adds negligible
compute at inference time — a single forward pass through a small MLP.

## 2.3 Budget Allocation

At inference, we compute Poincaré distances from the projected query to
each projected document:
$$\delta_i = d_{\mathbb{H}}(f_\theta(q), f_\theta(d_i))$$

Budget is allocated inversely proportional to distance:
$$b_i = \frac{1/(\delta_i + \epsilon)}{\sum_j 1/(\delta_j + \epsilon)}
\cdot B_{\text{total}}$$

where $\epsilon = 0.1$ prevents division by zero and
$B_{\text{total}}$ is the target number of sentences to retain
(typically 30% of total sentences across all documents).

Each document receives at least 1 sentence (floor constraint).

## 2.4 Sentence Selection

Within each document $d_i$, we select the top-$b_i$ sentences by
cosine similarity between sentence embeddings and the query embedding:
$$s_j^* = \text{top-}b_i \left\{ \frac{\text{emb}(s_j) \cdot
\text{emb}(q)}{\|\text{emb}(s_j)\| \cdot \|\text{emb}(q)\|}
\right\}_{j=1}^{|d_i|}$$

Selected sentences are kept in their original order within each
document. Documents are ordered by ascending Poincaré distance
(most relevant first) in the final compressed context.

## 2.5 Why Two Stages?

The two-stage design separates the "which document" decision (geometric,
learned) from the "which sentence" decision (semantic, cosine-based).
This separation is critical because:

1. **Budget routing requires global context** — deciding how much to
   allocate to $d_i$ depends on all other documents' relevance.
   Poincaré distance provides this via a single distance computation.

2. **Sentence selection is local** — once the budget is fixed, selecting
   the best sentences within a document is a standard ranking problem
   that cosine similarity handles well.

3. **LLMLingua-2's failure mode** — by operating at the token level
   without budget routing, it preserves high-entropy tokens from
   irrelevant documents while potentially discarding answer-containing
   tokens from relevant ones. Our experiments confirm this: LLMLingua-2
   scores 0.468 EM vs our 0.592 EM on HotpotQA at 30% compression.
