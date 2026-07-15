# 叠图: 两区各画 test_acc(能力) 与 权重漂移(lazy 判据); PR 关联代理单独出
import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

d = json.load(open("smoke_out.json"))

def grok_step(h, thr=0.30):
    for s, te in zip(h["step"], h["te"]):
        if te >= thr:
            return s
    return None

fig, ax = plt.subplots(1, 2, figsize=(13, 5))
for tag, c in [("rich", "tab:red"), ("lazy", "tab:blue")]:
    h = d[tag]
    ax[0].plot(h["step"], h["te"], color=c, label=f"{tag} test_acc")
    ax[0].plot(h["step"], h["tr"], color=c, ls=":", alpha=0.4)
    ax[1].plot(h["step"], h["pr"], color=c, label=f"{tag} PR(hidden)")
    gs = grok_step(h)
    if gs is not None:
        ax[0].axvline(gs, color=c, ls="--", alpha=0.6)
        ax[1].axvline(gs, color=c, ls="--", alpha=0.6)

ax[0].set_title("capability: test acc (dotted=train)\nvline = emergence step (te>=0.30)")
ax[0].set_xlabel("step"); ax[0].set_ylabel("accuracy"); ax[0].legend()
ax[1].set_title("correlation proxy: hidden participation ratio\nlower PR = neurons more correlated")
ax[1].set_xlabel("step"); ax[1].set_ylabel("PR (eff. dim)"); ax[1].legend()
plt.tight_layout()
plt.savefig("smoke_plot.png", dpi=110)

# 文本判决
print("=== VERDICT DATA ===")
for tag in ("rich", "lazy"):
    h = d[tag]
    print(f"[{tag}] emergence(te>=0.30) step = {grok_step(h)}, "
          f"final te = {h['te'][-1]:.3f}, "
          f"PR: {h['pr'][0]:.1f} -> min {min(h['pr']):.1f} -> {h['pr'][-1]:.1f}, "
          f"drift final = {h['drift'][-1]:.2f}")
print("SAVED smoke_plot.png")