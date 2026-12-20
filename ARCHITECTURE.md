# 技能结构

目标：将合同原文及可选的简体、繁体译文整理为 General Contract Management 可导入的 UTF-8 JSON TXT。

- SKILL.md：技能入口、文件角色、配对、生成与交付规则。
- agents/openai.yaml：技能显示信息。
- references/numbering-rules.md：编号、标题、关系图名称及来源清单规范。
- references/import-format.md：字段格式、元数据及实际导入核对流程。
- scripts/validate_contract.py：静态校验及来源清单核对。
- scripts/verify_import.cjs：基于 Playwright 的隔离浏览器导入验证。
- tests/test_contract_import.py：静态及可选浏览器回归。

静态回归：python -B tests/test_contract_import.py -v。
设置 GCM_APP_ROOT 为目标应用根目录后，同一命令包含六组隔离浏览器样本。需要 Node.js、Playwright 和 Chromium；可用 GCM_PLAYWRIGHT_MODULE、GCM_BROWSER_EXECUTABLE 指定安装位置。JavaScript 语法检查：node --check scripts/verify_import.cjs。

技能的七个原始文件直接位于仓库根目录及原有子目录，保持原始相对路径，可整体安装为 contract-import-builder 技能目录。
