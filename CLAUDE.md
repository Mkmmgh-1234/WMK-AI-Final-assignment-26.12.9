# 项目约定（供 Claude Code 参考）

## 项目目标

本仓库是「基于 DeepSeek Harness 的生物信息学工作平台」的最终作业。你（Claude Code）负责完成全部代码与文档工作，任务需求已在你收到的提示词中完整给出，请严格按要求实现。

## 关键信息

- 远程仓库：https://github.com/Mkmmgh-1234/WMK-AI-Final-assignment-26.12.9
- 默认分支：main（当前仅有 Initial commit + 占位 README.md）
- 本地 git 身份已配置：Mkmmgh-1234 <206887243+Mkmmgh-1234@users.noreply.github.com>
- 仓库凭据已缓存在 Windows Credential Manager，`git push` 可直接推送，无需交互输入。

## 落盘约定

- 所有源码、文档、示例数据、测试都放在本仓库内（本仓库位于 `D:\DSHWorkSpace\WMK-AI-Final-assignment-26.12.9`）。
- 不要写到 C 盘其他位置；临时文件可用系统临时目录，但最终产物一律进仓库。

## 技术约束（来自需求）

- Python 实现；插件采用统一基类/注册机制；提供 `requirements.txt` 与配置文件。
- 代码含类型注解与关键注释；本地可运行 demo（含示例 FASTA 数据）。
- 至少 3 个独立可插拔插件；定义 tool schema（名称/描述/参数/返回格式）；支持多插件串联。
- 结果校验（schema、数值合理性、失败重试/降级），校验失败返回明确错误说明。
- 至少 2 类图表（HTML/PNG 嵌入报告）；报告为 Markdown/HTML，含需求描述、插件链、参数、结果表格、图表、结论摘要。
- 交付物：完整源码（主程序 + 3+ 插件 + 测试用例）、《用户操作手册》、按日期的《开发日志》、README（简介/架构图/快速开始/目录结构/插件列表/示例截图/许可证）。
- 一条自然语言指令能触发至少 2 个插件串联并产出含图表的报告。

## 工作方式

- 分阶段完成：先搭建主程序与插件基类/注册机制，再逐个实现插件与 tool schema，接着做校验层、可视化、报告生成，最后补测试、示例数据、demo，并编写手册/开发日志/README。
- 每完成一个阶段，用清晰的 commit message 提交到本地 git；全部完成后推送到远程 main 分支。
- 尽量在本地实际运行 demo 与测试，确认能跑通后再提交。
