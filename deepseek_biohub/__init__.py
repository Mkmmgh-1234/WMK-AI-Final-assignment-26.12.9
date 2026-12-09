"""DeepSeekBioHub —— 基于 DeepSeek Harness 插件的生物信息学工作平台。

包结构：
- core:    插件基类、注册机制、配置、结果校验、重试与多插件串联
- plugins: 可插拔的生物信息学插件（GC 含量、k-mer、ORF、基序扫描等）
- data:    FASTA 解析与序列数据模型
- viz:     matplotlib / plotly 图表渲染（PNG + HTML）
- report:  Markdown / HTML 报告生成
- nl:      自然语言指令解析（规则引擎 + 可选 LLM Function Calling）
"""

__version__ = "0.1.0"

__all__ = ["__version__"]
