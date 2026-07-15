# smoke test: 能力涌现 与 关联建立(隐层激活因子化崩塌) 的时间对齐
#   任务: modular addition (a+b) mod p —— 已知会出现 grokking/涌现相变
#   两区: rich(小 alpha,特征学习)  vs  lazy(大 alpha,近似线性化/NTK)
#   信号: test_acc(能力) / 激活参与比 PR(关联代理) / 权重漂移(lazy 判别)
import torch, torch.nn as nn, json   # 避开 torch2.3/numpy2 的 ABI 冲突, 全程纯 torch

torch.manual_seed(0)
DEV = "cpu"
P = 31                      # 模数
H = 256                     # 隐层宽度
TRAIN_FRAC = 0.5
STEPS = 12000
EVAL_EVERY = 100
WD = 1.0                    # 权重衰减: grokking 的关键
LR = 1e-3

def make_data(p):
    a = torch.arange(p).repeat_interleave(p)
    b = torch.arange(p).repeat(p)
    y = (a + b) % p
    # 输入: one-hot(a) 拼 one-hot(b) => 2p 维
    X = torch.zeros(p * p, 2 * p)
    idx = torch.arange(p * p)
    X[idx, a] = 1.0
    X[idx, p + b] = 1.0
    return X, y.long()

X, Y = make_data(P)
n = X.shape[0]
perm = torch.randperm(n)
ntr = int(n * TRAIN_FRAC)
tr, te = perm[:ntr], perm[ntr:]
Xtr, Ytr, Xte, Yte = X[tr], Y[tr], X[te], Y[te]
probe = Xtr[:min(256, ntr)]   # 固定探针批, 用于测激活关联


class MLP(nn.Module):
    # f(x) = alpha * W2 @ relu(W1 x)
    #   Chizat-Bach lazy 化: alpha 大 => 权重几乎不动(近线性/NTK 区)
    #                        alpha 小 => 特征学习(rich 区)
    def __init__(self, din, h, dout, alpha):
        super().__init__()
        self.fc1 = nn.Linear(din, h)
        self.fc2 = nn.Linear(h, dout, bias=False)
        self.alpha = alpha
        # rich/lazy 公平起见: 用相同基初始化, 再按 1/alpha 缩权重,
        # 使 t=0 输出尺度与 alpha 无关(只改变动力学, 不改初始函数)
        with torch.no_grad():
            self.fc2.weight /= alpha

    def hidden(self, x):
        return torch.relu(self.fc1(x))

    def forward(self, x):
        return self.alpha * self.fc2(self.hidden(x))


def participation_ratio(acts):
    # 隐层激活协方差谱的有效维数; 值越低 => 神经元越关联(结构化)
    a = acts - acts.mean(0, keepdim=True)
    c = (a.T @ a) / a.shape[0]
    ev = torch.linalg.eigvalsh(c).clamp(min=0)
    s = ev.sum()
    if s <= 0:
        return 0.0
    return float((s * s) / (ev * ev).sum())


@torch.no_grad()
def acc(model, x, y):
    return float((model(x).argmax(1) == y).float().mean())


def run(alpha, tag):
    torch.manual_seed(0)
    m = MLP(2 * P, H, P, alpha).to(DEV)
    W1_0 = m.fc1.weight.detach().clone()
    opt = torch.optim.AdamW(m.parameters(), lr=LR, weight_decay=WD)
    lossf = nn.CrossEntropyLoss()
    hist = {"step": [], "tr": [], "te": [], "pr": [], "drift": []}
    for step in range(STEPS + 1):
        m.train()
        opt.zero_grad()
        lossf(m(Xtr), Ytr).backward()
        opt.step()
        if step % EVAL_EVERY == 0:
            m.eval()
            pr = participation_ratio(m.hidden(probe).detach())
            drift = float((m.fc1.weight.detach() - W1_0).norm() / W1_0.norm())
            hist["step"].append(step)
            hist["tr"].append(acc(m, Xtr, Ytr))
            hist["te"].append(acc(m, Xte, Yte))
            hist["pr"].append(pr)
            hist["drift"].append(drift)
            print(f"[{tag}] step={step:5d} tr={hist['tr'][-1]:.3f} "
                  f"te={hist['te'][-1]:.3f} PR={pr:6.1f} drift={drift:.3f}",
                  flush=True)
    return hist


if __name__ == "__main__":
    out = {}
    out["rich"] = run(alpha=1.0, tag="rich")
    out["lazy"] = run(alpha=60.0, tag="lazy")
    json.dump(out, open("smoke_out.json", "w"))
    print("SAVED smoke_out.json", flush=True)