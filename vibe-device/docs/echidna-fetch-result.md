# Echidna 获取结果
**2026-08-24，workflow 完成**

## 结论

**全文不可获取**。所有路径失败。

## 尝试路径（6 条）

| 路径 | 结果 | 证据 |
|---|---|---|
| Semantic Scholar PDF API | ❌ | `isOpenAccess: false`, `openAccessPdf.status: "CLOSED"`, `url: ""` |
| Unpaywall | ❌ | `is_oa: false`, `oa_status: "closed"`, `best_oa_location: null` |
| OpenAlex | ❌ | `oa_status: "closed"`, `any_repository_has_fulltext: false` |
| Crossref | ❌ | 仅 ACM 内部链接，`intended-application: "text-mining"` (restricted) |
| DBLP | ❌ | `access: "closed"`, 仅 DOI 链接 |
| eScholarship (UC 开放仓库) | ❌ | 搜索 "Devon Merrill" + "Echidna" + "mechatronic" 空结果 |

## 已知信息（从元数据）

- **标题**：Echidna: mixed-domain computational implementation via decision trees
- **作者**：Devon J. Merrill (通讯作者), Jorge Garza, Steven Swanson，全 UC San Diego
- **场地**：ACM Symposium on Computational Fabrication (SCF) 2019
- **DOI**：10.1145/3328939.3329004
- **日期**：2019-06-16
- **篇幅**：12 页 (article no. 5, pages 5:1-5:12)
- **引用数**：9 篇（Semantic Scholar，但元数据大多缺失）

## 摘要内容（Semantic Scholar 完整摘要）

> Custom mechatronic devices offer personalized functionality, but also come with many non-functional requirements that are unfamiliar to those inexperienced with electronics such as current draw and servo power. The Echidna prototype system enables non-electrical engineers to move from conception to implementation with their mechatronic ideas by generating and searching through a design space that automatically fills in supporting requirements, such as PCB placement and wiring, around their functional specification. The space is modeled as a decision tree whose root is the user's list of lights, motors, sensors, and other functional components that need to be connected, powered, and controlled. **Once found, a complete and valid design can be used to synthesize geometry for 3D printing, circuits, and firmware** resulting in a set of "plug and fabricate" files for creating their device. We demonstrate how Echidna realizes several designs and discuss how it can be further customized to task-specific applications.

### 关键点

1. **三产物生成确认**："synthesize geometry for 3D printing, circuits, and firmware"
2. **"complete and valid" 的含义不明**："valid" 是决策树搜索约束（剪枝不可行分支），还是事后核验？
3. **摘要未提**：validation, verification, checking, oracle, consistency, cross-domain, detect, ensure, confirm（任何核验相关词汇）

## agent 的判断（正确）

> "abstract's silence on validation is not evidence of absence — a 12-page paper can easily discuss post-generation checking without surfacing it in the abstract, so treating the abstract as a negative answer to Q1 would be unsound in either direction."

**不能从摘要沉默推断"Echidna 确认无核验"**。12 页论文可以有核验章节但不写进摘要。

## 剩余未试路径（需要特定条件）

1. **ACM Digital Library via institutional subscription**（需要图书馆代理或 UCSD 校内）
2. **Merrill 博士论文**（ProQuest 或 UCSD eScholarship，后者已试但空）
3. **直接联系作者**：jgarzagu@eng.ucsd.edu（Jorge Garza），sswanson@cs.ucsd.edu（Swanson）
4. **重试** `cseweb.ucsd.edu/~jgarzagu/pdfs/Merrill_SCF2018_Echidna_MixedDomainComputationalImpl.pdf` 从非受限网络

## 对我们项目的影响

### 保守假设（Echidna 有核验）

产物级差异点消失，剩余主张：
- 实测检出率（36/36 和 27/27 vs Echidna 的"demonstrates... several designs"无定量）
- **磁盘注入 harness**（暴露内存注入盲区，1/5 代价实测）
- **可判定静态溯源谓词**（如果遇到第二个锚定实例）

### 乐观假设（Echidna 无核验）

"生成 + 验证"组合仍有价值，加上上面三条。

### 工程不受影响

无论哪种情况：
- 做出三个设备
- 检出率守住（mutation benchmark）
- 系统能用（PCB 可打板、固件可烧、外壳可打印）

这些都是交付物，不依赖 Echidna 有无核验。

## 下一步

**接受不确定性，两手准备**：

1. **继续工程**：扩展生成器 → 第三设备 → 验证 → 数据
2. **写论文时两种框法都准备**：
   - 如果后续找到全文证明 Echidna 有核验：主张"实测检出率 + 磁盘注入方法"
   - 如果证明无核验（或一直拿不到全文）：主张"生成 + 验证组合 + 实测"
3. **引用时诚实**：cite Echidna 为三产物生成先例，说明"全文不可获取，基于摘要推断"
4. **审稿时应对**：如果审稿人有 ACM 订阅并读了全文指出 Echidna 有核验，那就接受这个事实，改主张为窄口那三条

## 附：workflow 输出摘录

```
No open-access PDF exists. Verified across four independent metadata sources,
all agreeing the paper is paywalled.

Q1–Q5 remain **unanswered**. I did not attempt to substitute inference from
the abstract for full text, because the abstract's silence on validation is
not evidence of absence — a 12-page paper can easily discuss post-generation
checking without surfacing it in the abstract, so treating the abstract as a
negative answer to Q1 would be unsound in either direction.

Remaining untried paths that need either credentials or a different network
egress: ACM DL via institutional subscription (UCSD or your own library proxy);
Merrill's PhD dissertation, which likely contains an Echidna chapter and may be
in eScholarship, UC's open repository; direct email to Merrill or Swanson for
an author copy.
```
