# 阅读清单

每周精读 1 篇（★ 为必读），其余按需泛读。清单凭记忆整理，arXiv 编号在读之前核对一下；
2026 年下半年以后的新工作在阶段二（2027-03）统一检索补充。

## 阶段一：打基础（2026-12 → 2027-02）

**12 月 · Circuits 与内部结构**
- ★ Elhage et al. 2021, *A Mathematical Framework for Transformer Circuits* — transformer-circuits.pub/2021/framework
- ★ Olsson et al. 2022, *In-context Learning and Induction Heads* — arXiv:2209.11895
- ★ Belrose et al. 2023, *Eliciting Latent Predictions with the Tuned Lens*（含 logit lens 背景）— arXiv:2303.08112
- ★ Heimersheim & Nanda 2024, *How to Use and Interpret Activation Patching* — arXiv:2404.15255
- Nanda et al. 2023, *Progress Measures for Grokking via Mechanistic Interpretability* — arXiv:2301.05217

**1 月 · 因果干预**
- ★ Wang et al. 2022, *Interpretability in the Wild: IOI* — arXiv:2211.00593
- ★ Zhang & Nanda 2023, *Towards Best Practices of Activation Patching* — arXiv:2309.16042
- ★ Meng et al. 2022, *Locating and Editing Factual Associations in GPT (ROME)* — arXiv:2202.05262
- ★ Conmy et al. 2023, *Towards Automated Circuit Discovery (ACDC)* — arXiv:2304.14997
- Chan et al. 2022, *Causal Scrubbing*（Redwood Research）
- Geiger et al. 2023, *Finding Alignments Between Interpretable Causal Variables and Distributed Neural Representations (DAS)* — arXiv:2303.02536
- Makelov et al. 2023, *Is This the Subspace You Are Looking For?*（patching 的错觉）— arXiv:2311.17030

**2 月 · Superposition 与 SAE**
- ★ Elhage et al. 2022, *Toy Models of Superposition* — arXiv:2209.10652
- ★ Bricken et al. 2023, *Towards Monosemanticity* — transformer-circuits.pub/2023/monosemantic-features
- ★ Templeton et al. 2024, *Scaling Monosemanticity* — transformer-circuits.pub/2024/scaling-monosemanticity
- ★ Gao et al. 2024, *Scaling and Evaluating Sparse Autoencoders (TopK)* — arXiv:2406.04093
- Cunningham et al. 2023, *Sparse Autoencoders Find Highly Interpretable Features* — arXiv:2309.08600
- Lieberum et al. 2024, *Gemma Scope* — arXiv:2408.05147

## 阶段二：找问题（2027-03 → 2027-05）

**SAE 的批评与评估**（批判性评估类论文的沃土）
- ★ Sharkey et al. 2025, *Open Problems in Mechanistic Interpretability* — arXiv:2501.16496 （选题地图，必读）
- ★ Kantamneni et al. 2025, *Are Sparse Autoencoders Useful? A Case Study in Sparse Probing* — arXiv:2502.16681
- Chanin et al. 2024, *A is for Absorption*（feature absorption）— arXiv:2409.14507
- Heap et al. 2025, *Sparse Autoencoders Can Interpret Randomly Initialized Transformers* — arXiv:2501.17727
- Karvonen et al. 2025, *SAEBench* — arXiv:2503.09532

**特征回路与 attribution graphs**
- ★ Marks et al. 2024, *Sparse Feature Circuits* — arXiv:2403.19647
- ★ Anthropic 2025, *Circuit Tracing* 与 *On the Biology of a Large Language Model* — transformer-circuits.pub/2025/attribution-graphs
- Dunefsky et al. 2024, *Transcoders Find Interpretable LLM Feature Circuits* — arXiv:2406.11944
- Anthropic 2024, *Sparse Crosscoders for Cross-Layer Features and Model Diffing*

**表征、probing 与 steering**
- ★ Arditi et al. 2024, *Refusal in Language Models Is Mediated by a Single Direction* — arXiv:2406.11717
- Park et al. 2023, *The Linear Representation Hypothesis and the Geometry of LLMs* — arXiv:2311.03658
- Turner et al. 2023, *Activation Addition* — arXiv:2308.10248
- Li et al. 2022, *Emergent World Representations (Othello-GPT)* — arXiv:2210.13382
- Hewitt & Liang 2019, *Designing and Interpreting Probes with Control Tasks* — arXiv:1909.03368

## 阶段三、四

围绕锁定的题目做定向阅读：每周 1 篇最相关的工作，目标是写出扎实的 related work，并确认没有撞车。

## 工具与课程
- [ARENA 3.0](https://arena-education.github.io/ARENA_3.0/)：第 1 章（Transformer Interpretability）是阶段一的动手主干
- [TransformerLens](https://github.com/TransformerLensOrg/TransformerLens)、[nnsight](https://nnsight.net)、[SAELens](https://github.com/jbloomAus/SAELens)、[Neuronpedia](https://www.neuronpedia.org)
- Neel Nanda, *200 Concrete Open Problems in Mechanistic Interpretability* 及其后续的选题建议文章
