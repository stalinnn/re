# 从亥姆霍兹自由能到双曲朗道-金兹堡泛函

本文给出一条精简链路：亥姆霍兹自由能先被提升为给定序参量分布的约束自由能泛函；在粗粒化、长波和临界附近假设下，得到朗道-金兹堡（Landau-Ginzburg, LG）泛函；若序参量场定义在双曲空间上，则得到双曲 LG 泛函。该形式也可以为双曲语义空间中的上下文压缩提供一个场论解释。

---

## 1. 从亥姆霍兹自由能到约束自由能泛函

在正则系综中，亥姆霍兹自由能为

\[
F(T,V,N)=-k_B T\ln Z,
\qquad
Z=\mathrm{Tr}\,e^{-\beta H},
\qquad
\beta=\frac{1}{k_B T}.
\]

全局自由能 \(F\) 不描述空间结构。接近连续相变时，引入粗粒化序参量场 \(\phi(\mathbf r)\)。粗粒化尺度 \(\ell\) 满足

\[
a\ll \ell \ll \xi,
\]

其中 \(a\) 是微观尺度，\(\xi\) 是相关长度。给定序参量分布时，可定义约束自由能泛函

\[
e^{-\beta \mathcal F[\phi]}
=
\mathrm{Tr}_{\text{micro}}
\left[
e^{-\beta H}
\prod_{\mathbf r}
\delta\!\left(\phi(\mathbf r)-\hat\phi(\mathbf r)\right)
\right].
\]

它表示：只统计那些在粗粒化意义下产生同一 \(\phi(\mathbf r)\) 的微观构型。完整配分函数可写为

\[
Z=\int \mathcal D\phi\,e^{-\beta \mathcal F[\phi]}.
\]

在平均场或鞍点近似下，平衡自由能由主导构型给出：

\[
F\approx \min_\phi \mathcal F[\phi].
\]

这一步完成了

\[
F\quad\Longrightarrow\quad \mathcal F[\phi]
\]

的过渡。

---

## 2. 局域展开与梯度展开

若序参量近似均匀，\(\mathcal F[\phi]\) 可写为局域自由能密度的积分：

\[
\mathcal F[\phi]=\int d^d r\, f(\phi).
\]

临界点附近 \(\phi\) 较小，因此可做朗道展开：

\[
f(\phi)
=f_0+a_1\phi+\frac{a_2}{2}\phi^2+\frac{a_3}{3}\phi^3+\frac{a_4}{4}\phi^4+\cdots.
\]

若系统具有 \(\phi\to-\phi\) 对称性，奇次项消失。为保证稳定性取 \(a_4>0\)，并令

\[
a_2=a_0(T-T_c),\qquad a_0>0.
\]

加入外场 \(h\) 后，局域部分可写为

\[
f(\phi)=f_0+\frac{a_0}{2}(T-T_c)\phi^2+\frac{b}{4}\phi^4-h\phi.
\]

若 \(\phi(\mathbf r)\) 缓慢变化，还需要加入最低阶梯度代价：

\[
\frac{\kappa}{2}|\nabla \phi|^2.
\]

因此得到标准 LG 泛函：

\[
\boxed{
\mathcal F_{\mathrm{LG}}[\phi]
=
\int d^d r
\left[
f_0+\frac{a_0}{2}(T-T_c)\phi^2+\frac{b}{4}\phi^4
+\frac{\kappa}{2}|\nabla\phi|^2-h\phi
\right]
}
\]

其平衡方程为

\[
-\kappa\nabla^2\phi+a_0(T-T_c)\phi+b\phi^3-h=0.
\]

---

## 3. 从欧氏空间推广到双曲空间

LG 泛函本身并不要求空间必须是平直欧氏空间。若序参量定义在带度量 \(g\) 的流形 \(M\) 上，应将体积元、梯度项和拉普拉斯算子替换为几何协变形式：

\[
\mathcal F_g[\phi]
=
\int_M dV_g
\left[
f_0+\frac{a}{2}\phi^2+\frac{b}{4}\phi^4
+\frac{\kappa}{2}g^{ij}\partial_i\phi\partial_j\phi-h\phi
\right],
\]

其中

\[
dV_g=\sqrt{|g|}\,d^d x.
\]

对应的极小化方程为

\[
-\kappa\Delta_g\phi+a\phi+b\phi^3-h=0,
\]

其中 \(\Delta_g\) 是 Laplace-Beltrami 算子。

当 \(M=\mathbb H^d\) 时，得到双曲空间上的 LG 泛函。以庞加莱球模型为例，度量为

\[
ds^2=\frac{4L^2}{(1-\|x\|^2)^2}dx^2,
\qquad
K=-\frac{1}{L^2}.
\]

于是

\[
\boxed{
\mathcal F_{\mathbb H}[\phi]
=
\int_{\mathbb H^d} dV_g
\left[
f_0+\frac{a}{2}\phi^2+\frac{b}{4}\phi^4
+\frac{\kappa}{2}|\nabla_g\phi|^2-h\phi
\right]
}
\]

双曲空间的关键性质是体积随半径指数增长：

\[
\mathrm{Vol}(B_r)\sim e^{(d-1)r/L}.
\]

因此，双曲 LG 泛函天然适合描述层级结构、边界壳层、中心-外围分离，以及由测地距离控制的相关性衰减。

---

## 4. 和双曲上下文压缩的关系

在上下文压缩问题中，学习到的庞加莱空间可以看作一个负曲率语义流形：

- 查询 \(q\)：语义空间中的源点 \(z_q\)；
- 文档 \(d_i\)：语义空间中的离散点 \(z_i\)；
- 压缩预算 \(b_i\)：在 \(z_i\) 处应保留的信息密度；
- 双曲距离 \(d_{\mathbb H}(z_q,z_i)\)：查询与文档的信息耦合强度。

可以定义一个 query-conditioned 的双曲 LG 型自由能：

\[
\mathcal F_q[\rho]
=
\int_{\mathbb H^D} dV_g
\left[
\frac{\kappa}{2}|\nabla_g\rho|^2
+\frac{m^2}{2}\rho^2
+\frac{\lambda}{4}\rho^4
-J_q(z)\rho(z)
\right].
\]

其中 \(\rho(z)\) 表示语义位置 \(z\) 处的信息保留密度，\(J_q(z)\) 是由查询产生的源项。其鞍点方程为

\[
(-\kappa\Delta_g+m^2)\rho+\lambda\rho^3=J_q.
\]

在线性近似下，忽略 \(\rho^3\)：

\[
(-\kappa\Delta_g+m^2)\rho=J_q.
\]

若查询源集中在 \(z_q\)，解由双曲 Green function 给出：

\[
\rho(z)\sim G_{\mathbb H}(z,z_q).
\]

在大距离下，这类传播核通常随双曲测地距离衰减：

\[
G_{\mathbb H}(z,z_q)\sim e^{-\Delta d_{\mathbb H}(z,z_q)}.
\]

离散到文档集合上，就得到一种几何预算路由：

\[
b_i\propto \rho(z_i)
\sim e^{-\Delta d_{\mathbb H}(z_i,z_q)}.
\]

因此，HyperCompress 中的逆距离预算分配

\[
b_i\propto \frac{1}{d_{\mathbb H}(z_i,z_q)+\epsilon}
\]

可以理解为上述双曲传播核的简化单调近似；而 \(\mathrm{softmax}(-d_{\mathbb H})\) 则更接近传播子形式。

---

## 5. 近似条件与边界

这条推导依赖以下近似：

1. **粗粒化**：忽略微观细节，只保留介观序参量或信息密度场。
2. **小场展开**：只保留 \(\phi^4\) 或 \(\rho^4\) 以内的局域项。
3. **长波近似**：只保留最低阶梯度项 \(|\nabla_g\phi|^2\)。
4. **鞍点近似**：用自由能最小构型近似完整场积分。
5. **几何解释边界**：双曲 LG 与 AdS/CFT 共享负曲率几何直觉，但这里不是严格物理对偶；它是用于解释语义预算传播的有效场论类比。

---

## 6. 总结

整体链路可以压缩为：

\[
\boxed{
F=-k_BT\ln Z
\Longrightarrow
\mathcal F[\phi]
\Longrightarrow
\mathcal F_{\mathrm{LG}}[\phi]
\Longrightarrow
\mathcal F_{\mathbb H}[\phi]
}
\]

对应到上下文压缩：

\[
\boxed{
\text{query 是源，document 是双曲空间中的离散点，budget 是信息密度，压缩是双曲 LG 场的离散化预算路由。}
}
\]
