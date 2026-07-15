# §6 Related Work

## Prompt Compression

LLMLingua (Jiang et al., 2023) pioneered token-level prompt compression
using perplexity from a small language model as the retention criterion.
LLMLingua-2 (Pan et al., 2024) improved this with a trained
token-classification model (XLM-RoBERTa) that predicts which tokens to
keep. Both methods operate uniformly across documents — they optimize
information density without query-aware budget routing.

RECOMP (Xu et al., 2024) trains extractive and abstractive compressors
for retrieval-augmented generation. Unlike token-level methods, RECOMP
operates at the sentence/passage level but still allocates budget
uniformly across retrieved passages.

AutoCompressor (Chevalier et al., 2023) and ICAE (Ge et al., 2024)
learn to compress context into soft tokens via continued pretraining.
These require modifying the LLM architecture and are not applicable to
black-box API-based models.

HyperCompress differs from all above by introducing explicit
**budget routing** as a separate stage before content selection,
using learned geometric distance as the routing signal.

## Hyperbolic Embeddings in NLP

Poincaré embeddings (Nickel and Kiela, 2017) demonstrated that
hyperbolic space can represent hierarchical structures with far fewer
dimensions than Euclidean alternatives. Subsequent work applied
hyperbolic geometry to knowledge graph completion (MuRP, Balazevic
et al., 2019; AttH, Chami et al., 2020), graph neural networks
(HGCN, Chami et al., 2019), and text classification (HyperE,
Choudhary et al., 2021).

For retrieval, Holo-RAG (Anonymous, 2026) used Poincaré coordinates
to boost dense retrieval scores via multiplicative injection. However,
systematic evaluation showed that post-hoc geometric augmentation of
saturated dense retrievers yields minimal gains (§5.1 of our companion
paper). HyperCompress operates at a different layer — using geometry
for compression budget allocation rather than score augmentation —
where the geometric signal directly controls information flow.

HELM (Yang et al., 2025) proposed mixture-of-curvature experts for
hyperbolic LLMs, operating at the model architecture level. Our
approach is complementary: a lightweight projector atop any frozen
encoder, applicable to black-box LLMs.

## Multi-Hop Question Answering

HotpotQA (Yang et al., 2018), 2WikiMultiHopQA (Ho et al., 2020), and
MuSiQue (Trivedi et al., 2022) are standard benchmarks requiring
multi-document reasoning. Graph-augmented approaches (GraphRAG, Edge
et al., 2024; HippoRAG, Gutierrez et al., 2024) restructure the
retrieval pipeline using knowledge graphs. These are orthogonal to
compression — HyperCompress can be applied after any retrieval method
to compress the retrieved context before LLM consumption.

## Long-Context Evaluation

RULER (Hsieh et al., 2024) and LongBench (Bai et al., 2024) evaluate
LLM performance across context lengths. These benchmarks reveal that
even models claiming 128K context degrade significantly on complex
tasks beyond 32K tokens — motivating compression methods that preserve
task-relevant information while reducing context length.
