# DeepSeekBioHub

基于 **DeepSeek Harness 插件机制** 的生物信息学工作平台。输入一句自然语言指令，即可自动完成
「插件选择 → 多插件串联 → 结果校验 → 可视化 → 报告生成」的完整分析流程。

## 仓库地址

- 仓库 URL：https://github.com/Mkmmgh-1234/WMK-AI-Final-assignment-26.12.9

```bash
git clone https://github.com/Mkmmgh-1234/WMK-AI-Final-assignment-26.12.9.git
```

## 特性

- 🧩 **统一插件基类 + 注册机制**：`BioPlugin` 基类 + `PluginRegistry` 自动发现，插件即插即用；
- 🔧 **Function Calling 兼容的 tool schema**：每个插件声明名称 / 描述 / 参数 / 返回格式（JSON Schema）；
- ⛓️ **多插件串联**：上游输出（如 ORF 序列）可经点分路径绑定为下游输入；
- ✅ **结果校验**：JSON Schema 结构校验 + 数值合理性检查，失败给出明确错误说明；
- 🔁 **失败重试 / 降级**：指数退避重试，耗尽后降级返回；
- 📊 **三类图表**：柱状图 / 直方图 / 散点图，PNG（matplotlib）+ 交互式 HTML（Plotly）；
- 📝 **双格式报告**：Markdown + HTML，含需求描述、插件链、参数、结果表格、图表、结论摘要；
- 🌐 **自然语言驱动**：规则引擎解析（离线可用）+ 可选 DeepSeek Function Calling（自动回退）。

## 架构图

```mermaid
flowchart LR
    NL[自然语言指令] --> P[NLPlanner 解析指令]
    P --> PL[Pipeline 插件链]
    subgraph plugins[可插拔插件]
        GC[gc_content]
        ORF[orf_finder]
        KM[kmer_frequency]
        MT[motif_scan]
    end
    PL --> plugins
    plugins --> V[validator 结果校验]
    V --> R[retry 重试/降级]
    R --> VIZ[ChartRenderer 可视化]
    R --> REP[ReportGenerator 报告]
    VIZ --> REP
    REP --> MD[Markdown]
    REP --> HTML[HTML]
```

```
自然语言指令
    │  NLPlanner（规则引擎 / LLM Function Calling）
    ▼
Pipeline ──► gc_content ──► orf_finder ──► kmer_frequency ──► motif_scan
    │                            │               ▲                 ▲
    │                            └── orf_sequences（数据流串联）────┘
    ▼
validator（schema + 数值合理性）→ retry（重试/降级）
    ▼
ChartRenderer（PNG + HTML）──► ReportGenerator（Markdown + HTML）
```

## 快速开始

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 一键 demo（示例数据 + 4 插件串联 + 图表 + 报告）
python run_demo.py

# 3. 或直接用自然语言指令
python main.py run "分析 data/examples/sample.fasta 的 GC 含量、查找 ORF，并对 ORF 做 k-mer 统计与 TATAA 基序扫描"
```

产物位于 `output/`：

- `output/reports/report_*.md` —— Markdown 报告
- `output/reports/report_*.html` —— HTML 报告（嵌入 PNG + 交互式图表）
- `output/charts/*.png` / `*.html` —— 图表

更多命令：

```bash
python main.py list-plugins   # 列出插件
python main.py list-tools     # 导出 Function Calling 工具定义
```

## 目录结构

```
.
├── main.py                     # 命令行入口（list-plugins / list-tools / run）
├── run_demo.py                 # 一键 demo
├── config.yaml                 # 全局配置
├── requirements.txt            # 运行依赖
├── deepseek_biohub/
│   ├── core/                   # 内核：配置、插件基类、注册表、校验、重试、管线
│   ├── plugins/                # 可插拔插件（gc_content 等 4 个）
│   ├── data/                   # FASTA 解析、序列模型、示例数据生成
│   ├── viz/                    # matplotlib / plotly 图表渲染
│   ├── report/                 # Markdown / HTML 报告生成
│   └── nl/                     # 自然语言指令解析
├── data/examples/sample.fasta  # 示例 FASTA 数据
├── tests/                      # pytest 测试用例
├── docs/
│   ├── 用户操作手册.md
│   ├── 开发日志.md
│   └── images/                 # 示例截图
└── output/                     # 运行产物（报告 / 图表，已 gitignore）
```

## 插件列表

| 插件 | 说明 | 关键参数 |
| --- | --- | --- |
| `gc_content` | GC 含量与碱基组成统计 | `sequences` / `fasta` |
| `kmer_frequency` | k-mer 频率统计 | `k`（默认 3）、`top_n` |
| `orf_finder` | ORF 查找（输出可串联的 ORF 序列） | `min_length`（默认 90）、密码子 |
| `motif_scan` | 基序扫描（位置 + 上下文） | `motif`（必填）、`window` |

## 示例截图

以下为 `run_demo.py` 生成的四张图表（`docs/images/` 下为原始 PNG，交互式 HTML 见 `output/charts/`）：

**各序列 GC 含量（柱状图）**

![GC 含量](docs/images/gc_content.png)

**ORF 长度分布（直方图）**

![ORF 长度分布](docs/images/orf_length_hist.png)

**高频 k-mer（柱状图）**

![高频 k-mer](docs/images/kmer_top.png)

**基序出现位置（散点图）**

![基序位置](docs/images/motif_positions.png)

## 测试

```bash
python -m pytest -q
```

覆盖 FASTA 解析、4 个插件、结果校验与重试/降级、多插件串联、端到端集成，共 28 个用例。

## 许可证

[MIT](LICENSE)
