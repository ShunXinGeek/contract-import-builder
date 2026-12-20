# 导入格式与验证

## 文件和字段

- 入口是「新合同导入」。文件本身是 UTF-8 的标准 JSON 对象。省略外层 `clauses` 包装、代码围栏、变量声明、注释和末尾逗号。
- 每个编号唯一。条目字段是 `title`（原条款标题）、`content`（原文）、`translation`（简体译文）和 `translation_tc`（繁体译文）。四个字段均使用字符串，前两个为生成规范必填。程序可以收录只有标题或正文的条目，因此导入确认条数无法单独证明字段完整。本 Skill 仅生成这四种条款字段，程序自己的批注等扩展数据不纳入此格式。
- 为确保文档可以显示，把正文的多段内容转换为基础 HTML，如 `<p>`、`<br>`、`<strong>` 和 HTML 表格。单段也可以用纯文本。正文会按 HTML 显示，字面量 `&`、`<`、`>` 分别转为 `&amp;`、`&lt;`、`&gt;`。通过序列化器处理 JSON 双引号、反斜杠及换行。段落对应利于阅读，程序按条款定位译文。
- 阅读器在繁体视图会用简体译文填补缺失的繁体译文。只有繁体译文时，在「繁」视图核验，简体字段可省略。

```json
{
  "1": {
    "title": "1. Documents",
    "content": "<p>Keep the records. See Clause 2.</p>",
    "translation": "<p>保存记录。见第 2 条。</p>",
    "translation_tc": "<p>保存紀錄。見第 2 條。</p>"
  },
  "2": {
    "title": "2. Inspection",
    "content": "Make the records available for inspection."
  }
}
```

## 元数据和编号

普通纯 JSON 在新建时询问简称与全称。按 [编号与标题规则](numbering-rules.md) 确定推荐简称，核对输入时转为大写后的标签。重名通常产生独立的“GCC (2)”等标签。覆盖合同导入会替换原有数据，不用于验收。

仅在用户要求自动填名且两项已确定时，可额外使用顶层 `"$contract":{"name":"General Conditions of Contract","shortName":"GCC"}`。该项不计入条数。不要生成或复制 sourceId，不把 $contract 或对象原型属性名当成条款键。旧式 CONTRACT_META 文件头会由当前版本先剥离再解析 JSON，部分旧版本行为不同。新生成文件不用旧文件头、反引号或 JS 片段，两个脚本只接收标准 JSON。

## 实际导入核对

先核对来源清单，再在隔离环境使用最终 TXT。推荐扩展清单，简称直接由清单提供。

```text
python -B "<skill目录>/scripts/validate_contract.py" "<合同.txt>" --manifest "<来源清单.json>"
node "<skill目录>/scripts/verify_import.cjs" "<应用根目录>" "<合同.txt>" --manifest "<来源清单.json>" --name "<合同全称>"
```

- 旧清单或无清单时，静态脚本可用 --short-name GCC，浏览器脚本用 --short GCC。省略所有简称信息时浏览器使用 IMPORT_CHECK，仅可验证基本流程。没有扩展清单，图名只检查总数和一次列表点击，不能声称已对照全部标题。扩展清单每项须有 graphTitle。静态检查比对 expectedTitle，警告仅供定位，不能证明合同文字或译文语义准确。
- 跨文件可加 --related "<关联.txt>" 先导入另一份含 $contract 名称的独立测试合同。关联文件先独立校验。用户原件无元数据时，只在临时测试副本补入已确认的名称。当前脚本支持一个关联文件，更多文件使用隔离浏览器手工核对。
- 浏览器脚本使用 Playwright 和 Chromium，可用 GCM_PLAYWRIGHT_MODULE 和 GCM_BROWSER_EXECUTABLE 指定安装位置。通过本机临时端口和全新上下文运行，拦截外部网络，禁用 Service Worker。核对新建确认、入库键及四字段、原文与表格结构、简繁显示、默认书签、清单指定的正文跳转和关系图。检查输出 links_checked 和 graph_titles_checked，零项代表未做相应对照。
- 手工验收也只用隔离环境。点击“导入合同数据 → 新合同导入”，检查名称、数量与标签，打开正文和各语种，区分缺失译文、简体回退及原有繁体。核对表格边界、书签位置、关系图中关键条款标题、引用原句和所在文件、面板、完整目标编号。实际版本差异、测试阻碍及未核查项明确披露。
- Skill 回归运行 `python -B "<skill目录>/tests/test_contract_import.py" -v`。设置环境变量 GCM_APP_ROOT 为当前应用根目录后包含六组隔离浏览器样本，否则只跑静态用例。
