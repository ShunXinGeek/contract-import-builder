# contract-import-builder

为 General Contract Management 合同阅读器生成可导入的 UTF-8 纯 JSON TXT 的技能。

按原编号配对合同原文与可选的简体、繁体译文，保留条款、附表、标题及引用，并提供静态校验和隔离浏览器导入验证。

## 使用

将本仓库复制到技能目录 contract-import-builder，确保 SKILL.md 位于该目录根部。调用技能时提供合同原文及需要配对的译文。

具体工作规则见 [SKILL.md](SKILL.md)，验证方式和依赖见 [ARCHITECTURE.md](ARCHITECTURE.md)。

## 验证

```sh
python -B tests/test_contract_import.py -v
node --check scripts/verify_import.cjs
```

设置 GCM_APP_ROOT 为目标应用根目录可额外运行六组隔离浏览器样本。实际导入脚本需要 Playwright 和 Chromium；环境变量配置见 [导入格式与验证](references/import-format.md)。
