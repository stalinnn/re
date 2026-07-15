"""Full-blooded FLAP baseline (FLAP ranking + bias compensation) vs Thermo-Dual.

Pilot: Qwen2.5-7B-Instruct, sp=0.50, seed 42, BoolQ/PIQA/HellaSwag.

Why this exists
---------------
README TODO asks for a *full-blooded* baseline so reviewers can't say "you only
compared importance criteria, not the complete published method". The complete
FLAP (An et al., AAAI'24) = fluctuation ranking (w·std) PLUS bias compensation:
the pruned neurons' expected contribution to down_proj output is absorbed into a
down_proj bias, so E[output] is preserved. Thermo-Dual uses NO such trick.

The fair-fight question: does Dual-Abs / Dual-Signed (no compensation) still
match/beat FLAP *with* bias compensation at sp=0.50?

Bias comp needs the SIGNED mean post-activation E[h_j] at down_proj input.
The cached npz only stores |E[X]| (sign discarded), so we re-collect fresh.
"""

import os
os.environ.setdefault("HF_HOME", "/root/autodl-tmp/huggingface_cache")
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("HF_DATASETS_TRUST_REMOTE_CODE", "1")
os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")

import gc
import json
import time
import argparse
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
from datasets import load_dataset
from transformers import AutoModelForCausalLM, AutoTokenizer

import lm_eval
from lm_eval.models.huggingface import HFLM

QWEN_SNAP = ("/root/autodl-tmp/huggingface_cache/hub/"
             "models--Qwen--Qwen2.5-7B-Instruct/snapshots/"
             "a09a35458c702b33eeacc393d103063234e8bc28")
RESULTS_DIR = Path("/root/phaser/热力学稀疏性/diagnostics/results")
DEVICE = "cuda"
DTYPE = torch.bfloat16
TASKS = ["boolq", "piqa", "hellaswag"]
BATCH_EVAL = 4
N_CALIB = 128
SEQ_LEN = 512
SPARSITY = 0.50
SEED = 42
METHODS = ["wanda", "flap", "flap_bias", "dual_abs", "dual_signed"]


def get_calib_ids(tokenizer, seed):
    ds = load_dataset("wikitext", "wikitext-2-raw-v1", split="train")
    text = "\n\n".join(t for t in ds["text"] if len(t.strip()) > 0)
    ids = tokenizer(text, return_tensors="pt", truncation=False)["input_ids"][0]
    rng = np.random.RandomState(seed)
    out = []
    for _ in range(N_CALIB):
        s = rng.randint(0, ids.numel() - SEQ_LEN - 1)
        out.append(ids[s:s + SEQ_LEN])
    return torch.stack(out, dim=0)


@torch.no_grad()
def collect_stats(model, calib_ids, num_layers, inter):
    """Forward stats at each down_proj input. Keeps the SIGNED mean E[h_j]
    (needed for FLAP bias comp) alongside the abs/rms/max stats."""
    mean_abs    = [torch.zeros(inter) for _ in range(num_layers)]
    mean_signed = [torch.zeros(inter) for _ in range(num_layers)]
    sq_sum      = [torch.zeros(inter) for _ in range(num_layers)]
    max_abs     = [torch.zeros(inter) for _ in range(num_layers)]
    n_tok = [0]

    def make_hook(li):
        def hook(m, inp, out):
            x = inp[0].detach().to(torch.float32).reshape(-1, inter)
            mean_abs[li]    += x.abs().sum(0).cpu()
            mean_signed[li] += x.sum(0).cpu()
            sq_sum[li]      += (x * x).sum(0).cpu()
            max_abs[li] = torch.maximum(max_abs[li], x.abs().max(0).values.cpu())
            if li == 0:
                n_tok[0] += x.shape[0]
        return hook

    handles = [model.model.layers[li].mlp.down_proj.register_forward_hook(make_hook(li))
               for li in range(num_layers)]
    t0 = time.time()
    for i in range(N_CALIB):
        model(input_ids=calib_ids[i:i+1].to(DEVICE))
        if (i + 1) % 32 == 0:
            print(f"  [stats] {i+1}/{N_CALIB} ({time.time()-t0:.0f}s)")
    for h in handles:
        h.remove()
    N = n_tok[0]
    print(f"[stats] {N} tokens, {time.time()-t0:.0f}s")

    st = {}
    for li in range(num_layers):
        signed = mean_signed[li] / N
        rms = torch.sqrt(sq_sum[li] / N)
        std = torch.sqrt(torch.clamp(sq_sum[li] / N - signed**2, min=0.0))
        W = model.model.layers[li].mlp.down_proj.weight.data.float()
        st[li] = {
            "mean_abs": mean_abs[li] / N,
            "mean_signed": signed,          # signed E[h_j], for bias comp
            "mean_signed_abs": signed.abs(),  # |E[h]|, for dual_signed ranking
            "max_abs": max_abs[li],
            "rms": rms,
            "std": std,
            "w_mag": W.abs().mean(0).cpu(),
        }
    return st


def topk(s, k):
    return torch.topk(s, k, largest=True).indices


def union_topk(scores, ks):
    sels = [topk(s, k) for s, k in zip(scores, ks)]
    union = torch.cat(sels).unique()
    total = sum(ks)
    if union.numel() >= total:
        return union[:total]
    rs = torch.zeros_like(scores[0])
    for s in scores:
        rs += torch.argsort(torch.argsort(s, descending=True)).float()
    rs[union] = float("inf")
    fill = torch.topk(rs, total - union.numel(), largest=False).indices
    return torch.cat([union, fill])


def keep_mask(method, st, ratio):
    w = st["w_mag"]
    n = w.numel()
    k = int(round(n * (1 - ratio)))
    if method == "wanda":
        idx = topk(w * st["rms"], k)
    elif method in ("flap", "flap_bias"):
        idx = topk(w * st["std"], k)
    elif method == "dual_abs":
        h = k // 2
        idx = union_topk([w * st["mean_abs"], w * st["max_abs"]], [h, k - h])
    elif method == "dual_signed":
        h = k // 2
        idx = union_topk([w * st["mean_signed_abs"], w * st["max_abs"]], [h, k - h])
    else:
        raise ValueError(method)
    keep = torch.zeros(n, dtype=torch.bool)
    keep[idx] = True
    return keep


def apply_mask(model, st, masks, num_layers, bias_comp):
    """Zero pruned neurons. If bias_comp, absorb their expected down_proj
    contribution sum_j W_down[:,j]*E[h_j] into a down_proj bias (FLAP trick)."""
    for li in range(num_layers):
        L = model.model.layers[li].mlp
        prune = (~masks[li]).to(DEVICE)
        if bias_comp:
            W = L.down_proj.weight.data.float()            # [hidden, inter]
            eh = st[li]["mean_signed"].to(DEVICE)          # signed E[h_j]
            contrib = (W[:, prune] * eh[prune]).sum(dim=1)  # [hidden]
            if L.down_proj.bias is None:
                L.down_proj.bias = nn.Parameter(
                    contrib.to(L.down_proj.weight.dtype))
            else:
                L.down_proj.bias.data.copy_(contrib.to(L.down_proj.bias.dtype))
        L.up_proj.weight.data[prune, :] = 0.0
        L.gate_proj.weight.data[prune, :] = 0.0
        L.down_proj.weight.data[:, prune] = 0.0


def snapshot(model, num_layers):
    return [{"up": model.model.layers[li].mlp.up_proj.weight.data.detach().cpu().clone(),
             "gate": model.model.layers[li].mlp.gate_proj.weight.data.detach().cpu().clone(),
             "down": model.model.layers[li].mlp.down_proj.weight.data.detach().cpu().clone()}
            for li in range(num_layers)]


def restore(model, snap, num_layers):
    for li in range(num_layers):
        L = model.model.layers[li].mlp
        L.up_proj.weight.data.copy_(snap[li]["up"].to(DEVICE))
        L.gate_proj.weight.data.copy_(snap[li]["gate"].to(DEVICE))
        L.down_proj.weight.data.copy_(snap[li]["down"].to(DEVICE))
        if L.down_proj.bias is not None:
            L.down_proj.bias.data.zero_()  # neutralise comp bias between runs


def extract_acc(res):
    out = {}
    for t, m in res["results"].items():
        if "acc_norm,none" in m:
            out[t] = m["acc_norm,none"]
        elif "acc,none" in m:
            out[t] = m["acc,none"]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--methods", nargs="+", default=METHODS)
    ap.add_argument("--seed", type=int, default=SEED)
    args = ap.parse_args()

    out_path = RESULTS_DIR / "flap_bias_pilot_qwen7b.json"
    results = json.loads(out_path.read_text()) if out_path.exists() else {}

    print(f"[load] Qwen2.5-7B ← {QWEN_SNAP}")
    tok = AutoTokenizer.from_pretrained(QWEN_SNAP)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    model = AutoModelForCausalLM.from_pretrained(
        QWEN_SNAP, torch_dtype=DTYPE, device_map={"": DEVICE},
        low_cpu_mem_usage=True)
    nl = model.config.num_hidden_layers
    inter = model.config.intermediate_size
    print(f"[load] layers={nl} inter={inter}")

    snap = snapshot(model, nl)
    hflm = HFLM(pretrained=model, tokenizer=tok, batch_size=BATCH_EVAL)

    print(f"\n{'#'*60}\n  collect stats seed={args.seed}\n{'#'*60}")
    calib = get_calib_ids(tok, args.seed)
    model.eval()
    st = collect_stats(model, calib, nl, inter)

    for method in args.methods:
        key = f"{method}@{SPARSITY:.2f}/seed{args.seed}"
        if key in results and "mean_acc" in results[key]:
            print(f"[skip] {key}")
            continue
        bias_comp = (method == "flap_bias")
        print(f"\n{'='*60}\n[run] {key} (bias_comp={bias_comp})\n{'='*60}")
        t0 = time.time()
        masks = [keep_mask(method, st[li], SPARSITY) for li in range(nl)]
        apply_mask(model, st, masks, nl, bias_comp)
        try:
            r = lm_eval.simple_evaluate(model=hflm, tasks=TASKS,
                                        num_fewshot=0, batch_size=BATCH_EVAL)
            acc = extract_acc(r)
            mean = float(np.mean(list(acc.values())))
            results[key] = {"method": method, "seed": args.seed,
                            "sparsity": SPARSITY, "bias_comp": bias_comp,
                            "acc": acc, "mean_acc": mean,
                            "wall_s": time.time() - t0}
            print(f"  acc={acc}\n  mean_acc={mean*100:.2f}  ({time.time()-t0:.0f}s)")
        except Exception as e:
            results[key] = {"method": method, "seed": args.seed,
                            "error": str(e)[:300]}
            print(f"[err] {key}: {e}")
        with open(out_path, "w") as f:
            json.dump(results, f, indent=2)
        restore(model, snap, nl)
        gc.collect(); torch.cuda.empty_cache()

    print(f"\n{'='*60}\n  PILOT SUMMARY (Qwen2.5-7B, sp=0.50, seed={args.seed})\n{'='*60}")
    print(f"  {'method':<14} {'BoolQ':>7} {'PIQA':>7} {'HSwag':>7} {'Mean':>7}")
    for method in args.methods:
        k = f"{method}@{SPARSITY:.2f}/seed{args.seed}"
        if k in results and "acc" in results[k]:
            a = results[k]["acc"]
            print(f"  {method:<14} {a['boolq']*100:>7.2f} {a['piqa']*100:>7.2f} "
                  f"{a['hellaswag']*100:>7.2f} {results[k]['mean_acc']*100:>7.2f}")


if __name__ == "__main__":
    main()