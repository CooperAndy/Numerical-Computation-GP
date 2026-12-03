# Numerical Computation Group Project — C module

**C 主责：误差理论、解析曲线收敛实验、独立验证 B 的数值核心及条件数分析。** 本模块依照 `NC_Group_Project_Team_Assignment`、`NC_Group_Project_Development_Plan` 中的 C 分工 / E0 / E1 设计。报告与课程要求仍以老师最终公告为准。

## 1. 放置位置（重要）

你现在的 Finder 里应当是下面这个结构：

```text
GP/
├── A_Delivery_updated/
├── B_Delivery_to_D/
│   ├── src/
│   │   ├── linear_system.py
│   │   └── periodic_spline.py
│   └── ...
├── D_module/
├── C/                       <-- 解压本 ZIP，把整个 C 文件夹放这里
│   ├── run_all.py
│   ├── project_paths.py
│   ├── experiments/
│   ├── docs/
│   ├── tests/
│   ├── requirements.txt
│   ├── figures/              <-- 自动生成 PNG
│   ├── results/              <-- 自动生成 CSV/JSON
│   └── reports/              <-- 自动生成运行摘要
└── 其他小组计划 .md / 项目 PDF
```

**不要把 B 的 `src` 复制进 C，也不要把 C 放进 B 内部。** 本代码直接加载 `../B_Delivery_to_D/src/periodic_spline.py` 和 `linear_system.py`，使用 B 的实际实现，不重复实现数值核心。B 的包里曾附有旧的 A 的 10 辆车，这不影响 C 的解析实验。

## 2. 在 macOS Terminal 里运行

打开终端，进入你的 GP 文件夹（用自己的真实路径代替下面地址）：

```bash
cd "/Users/你的用户名/Desktop/UIC/7学期/Numerical Computation (1001)/GP"
python3 --version
python3 -m pip install -r C/requirements.txt
python3 C/run_all.py
```

推荐 Python 3.11 或 3.12；使用虚拟环境更方便管理依赖：

```bash
cd "/你的实际路径/GP"
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r C/requirements.txt
python C/run_all.py
```

这里的两个 `cd` 只是路径示例；最方便的方法是在 Finder 中找到 GP 文件夹，将其拖入 Terminal 的 `cd ` 后面补全路径。

如果 B 文件夹的名称或位置与截图不同，可以指定：

```bash
python3 C/run_all.py --b-dir "/实际路径/B_Delivery_to_D"
```

如果想单独调整评价网格，可以使用 `--q 32768`；如果想只跑较少点数用于调试，可设置 `--ms 8 16 32`，但最终报告应使用原计划的全部 `8,16,32,64,128`。`q` 必须能被最大 `m` 整除。

## 3. 本模块会生成什么？

| 文件 | 功能 | 对应分工 |
|---|---|---|
| `results/e0_hand_and_lu.json` | 独立 PA=LU 行交换案例、4 节点周期 diamond 手算案例 | E0 / B 的独立复核 |
| `results/e0_independent_checks.csv` | 圆/椭圆、非均匀节点、SciPy 对照、节点与真实接缝左右极限 | E0 |
| `results/analytic_convergence.csv` | 椭圆 m=8,16,32,64,128 下的样条/折线误差、观察阶及 E·m^p | E1 |
| `results/grid_refinement.csv` | q=16384 与 32768 两套网格下的误差与观察阶变化 | E1 网格核查 |
| `results/conditioning.csv` | κ∞(A)、线性系统残差与后向误差、已知解制造测试、参考解差值 | 可靠性分析 |
| `figures/analytic_convergence.png` | 双对数图 + 四/二阶参考斜率 | E1 报告主图 |
| `figures/ellipse_overlay_m16.png` | 椭圆真值、样条、折线和插值节点叠加 | E1 展示 |
| `figures/conditioning.png` | 均匀周期矩阵条件数与理论上界 3 | 条件数报告 |
| `reports/run_summary.md` | 每次运行自动生成的实验摘要、诊断与局限 | 报告依据 |
| `results/environment.json` | 软件版本及 B/C 源文件 SHA256，供版本核对 | 复现 |

## 4. C 的理论与报告

请认真阅读 `docs/method_notes.md`。里面有周期样条系统、四阶误差模型及假设、`M_i=2c_i`、一阶/二阶导数接缝、κ∞≤3 的证明、各种误差的边界，以及报告建议。

**不要直接把自动生成的实验数字当成老师要求的人工验证。** 请你在自己的 Mac 上运行、检查图、对照课程公式，能解释每个 CSV 列和验收条件，再写到报告中。

这里的折线用于 C 的解析理论对照；全组最终 baseline 仍由 E 负责。这里不运行 A/D 的真实汽车评价，也不替 B 重建 20 辆车。

## 5. 快速自测

```bash
python3 -m unittest discover -s C/tests -v
```

该命令验证基础数学与数据接口；完整 E0/E1 检查由 `python3 C/run_all.py` 执行。

## 6. AI use 与个人贡献

本 C 模块中的脚本和初版理论笔记由 ChatGPT (OpenAI GPT-6) 协助生成。**请本人逐行理解、运行、修改、保留实验记录，并与全组的 AI Use Declaration 一并披露。** 严格区分「别人实现的 B 核心」和「C 独立验证 / 解析实验」，报告里不能把 B 的源代码写成 C 的原创。

建议 C 的贡献表述（以实际自行完成和复核为前提）：设计并实现解析曲线收敛实验和独立数值验证；检验 B 周期样条、接缝连续性与 SciPy 对照；完成矩阵条件数、后向误差与理论适用性分析；整理图表和解释。
