# §1 Introduction

Long-context language models can process 128K–1M tokens, yet their
accuracy on multi-hop reasoning degrades as context length grows
(Hsieh et al., 2024). Prompt compression addresses this by condensing
the input while preserving answer-relevant information. Existing methods
operate at the token level — LLMLingua-2 (Pan et al., 2024) retains
tokens with high perplexity under a small language model, while RECOMP
(Xu et al., 2024) trains abstractive compressors. These approaches
treat all documents in the context uniformly, optimizing local
information density without considering which documents are relevant
to the query.

For multi-hop question answering, this uniformity is wasteful. A
typical query requires evidence from 2–3 supporting documents among
10–50 candidates. Allocating equal compression budget to irrelevant
distractors squanders tokens that could preserve critical evidence.
The bottleneck is not "which tokens to keep" but "which documents
deserve more tokens."

We propose **HyperCompress**, a two-stage compression method that
separates budget routing from content selection:

1. **Budget routing** (geometric): A learned Poincaré projector maps
   queries and documents into hyperbolic space. Token budget is
   allocated inversely proportional to Poincaré distance — relevant
   documents receive more tokens.

2. **Content selection** (semantic): Within each document, sentences
   are selected by cosine similarity to the query, filling the
   allocated budget.

The key insight is that hyperbolic geometry provides sharper relevance
discrimination than Euclidean distance due to exponential volume growth
in the Poincaré ball. Documents far from the query (in the learned
hierarchy) are exponentially more distant, concentrating budget on the
few relevant documents.

Our contributions:

1. **A geometry-aware compression framework** that decomposes prompt
   compression into budget routing (learned Poincaré distance) and
   content selection (cosine similarity), outperforming token-level
   methods that conflate the two.

2. **An end-to-end trained Poincaré projector** (270K parameters atop
   frozen BGE-M3) that achieves 99–100% accuracy at ranking gold
   supporting documents closer to the query than distractors.

3. **Comprehensive evaluation** on three multi-hop QA datasets showing
   +5.3 EM on HotpotQA (p<0.001), +4.4 EM on MuSiQue (p<0.001), and
   +12.4 EM over LLMLingua-2 — all at 30% compression.

4. **Information-theoretic justification**: under concave information-
   retention assumptions, inverse-distance budget allocation is optimal,
   and hyperbolic geometry provides the sharpest distance-based
   relevance proxy.

5. **Scalability to long contexts**: on 50-document contexts (~28K
   chars), HyperCompress retains 93% of uncompressed F1 at 30%
   compression, outperforming uniform allocation at every compression
   rate tested.
