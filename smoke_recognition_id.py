# -*- coding: utf-8 -*-
"""
Smoke test: 承认框架 H_repro 的两设计识别能否分离竞争模型？
不是求真, 是逻辑一致性检验 —— 若分不开, 上一轮 floor 0.5 断言即被证伪。

DGP: 生育行为 F 由某机制驱动。四个候选:
  Becker      F ~ 绝对收入 log(y)
  Easterlin   F ~ 收入相对排名 rk
  Recognition F ~ 承认价格 R 到世代再生产下沿 L_bio 的对数距 (2.1 节)
  AK          F ~ identity gap, 与 Recognition 在个体行为层观测等价 (故意)

两设计提供正交外生变异:
  设计A 齐跌保排名: 全体 y×0.7, rk 不变, R 随 y 落, L_bio 外生锚不动
  设计B 承认稀释控收入: y 不变, R 单独贬值 (AI 叙事), rk 不变
"""
import numpy as np

RNG = np.random.default_rng(20260714)
N = 200_000

def make_pop():
    y = RNG.lognormal(mean=10.9, sigma=0.55, size=N)     # 年收入
    L_bio = np.quantile(y, 0.25)                          # 世代再生产物质下沿(准外生锚)
    R = y.copy()                                          # 基准: 承认价格≈收入(故共线)
    return y, R, L_bio

def rank_of(y):
    order = np.argsort(np.argsort(y))
    return order / (len(y) - 1)

def F_becker(y, R, L, rk):      return 0.30 * (np.log(y) - np.log(1e5))
def F_easterlin(y, R, L, rk):   return 0.80 * (rk - 0.5)
def F_recognition(y, R, L, rk): return 0.40 * (np.log(np.maximum(R, 1.0)) - np.log(L))
def F_ak(y, R, L, rk):          return 0.40 * (np.log(np.maximum(R, 1.0)) - np.log(L))

MODELS = {"Becker": F_becker, "Easterlin": F_easterlin,
          "Recognition": F_recognition, "AK": F_ak}

def design_A(y, R, L):          # 齐跌保排名
    return y * 0.7, R * 0.7, L
def design_B(y, R, L):          # 承认稀释控收入
    return y, R * 0.7, L

def dF(truth_fn, design_fn, y, R, L):
    """真实机制 truth_fn 下, 施加 design_fn 冲击, 估计生育行为均值变化及 bootstrap SE。"""
    rk0 = rank_of(y)
    F0 = truth_fn(y, R, L, rk0) + RNG.normal(0, 0.05, size=N)
    y1, R1, L1 = design_fn(y, R, L)
    rk1 = rank_of(y1)                      # 齐跌下排名不变, 稀释下也不变
    F1 = truth_fn(y1, R1, L1, rk1) + RNG.normal(0, 0.05, size=N)
    d = F1 - F0
    est = d.mean()
    se = d.std(ddof=1) / np.sqrt(N)
    return est, se

def moves(est, se, k=5.0):     # 判定"动/不动": 均值差是否显著偏离0
    return "MOVE" if abs(est) > k * se else "flat"

def main():
    y, R, L = make_pop()
    print(f"N={N:,}  L_bio(收入25分位)={L:,.0f}\n")
    header = f"{'真实机制':<14}{'设计A齐跌(ΔF,判定)':<28}{'设计B稀释(ΔF,判定)':<28}指纹"
    print(header); print("-" * len(header))
    fingerprints = {}
    for name, fn in MODELS.items():
        eA, sA = dF(fn, design_A, y, R, L)
        eB, sB = dF(fn, design_B, y, R, L)
        mA, mB = moves(eA, sA), moves(eB, sB)
        fp = (mA, mB)
        fingerprints[name] = fp
        print(f"{name:<14}{eA:+.4f} [{mA:<4}]{'':<12}{eB:+.4f} [{mB:<4}]{'':<12}{fp}")

    print("\n=== 识别判决 ===")
    from itertools import combinations
    inseparable = []
    for a, b in combinations(MODELS, 2):
        same = fingerprints[a] == fingerprints[b]
        tag = "不可分 (指纹相同)" if same else "可分"
        if same: inseparable.append((a, b))
        print(f"  {a:<12} vs {b:<12}: {tag}")

    n_pairs = len(list(combinations(MODELS, 2)))
    print(f"\n可区分对: {n_pairs - len(inseparable)}/{n_pairs}")
    if inseparable:
        print("关不掉的吸收器:", ", ".join(f"{a}~{b}" for a, b in inseparable))
    print("\n结论:", "两设计把 Becker/Easterlin 分离出来(floor>0), 但",
          "Recognition~AK 指纹相同 => 认同经济学关不掉(天花板卡死)."
          if inseparable else "全部可分 => 上一轮断言被推翻, floor 可到 1.")

if __name__ == "__main__":
    main()