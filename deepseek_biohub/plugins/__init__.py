"""可插拔生物信息学插件包。

各插件模块在导入时通过 BioPlugin.__init_subclass__ 自动注册到全局注册表。
包含插件：
- gc_content:     GC 含量统计
- kmer_frequency: k-mer 频率统计
- orf_finder:     ORF（开放阅读框）查找
- motif_scan:     基序扫描
"""
