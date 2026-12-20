# 编号与标题规则

## 从原件确定程序键

逐份核对目录、正文和引用。按原编号和所在范围识别独立条目，再单独确定 JSON 字符串键。新合同简称由文件名之外的证据或用户确定。不要为视觉统一重编，已有明确映射优先沿用。

| 原件 | 键 | 完整 title（默认书签） | 预期关系图（例） |
|---|---|---|---|
| Clause 3 和分栏标题 Assignment | 3 | Clause 3: Assignment | GCC 3 · Assignment |
| SCC 3B 和 (Not used) | SCC3B | SCC 3B: (Not used) | SCC3B · (Not used) |
| SCC 23 和 Amendment to GCC Clause 8 | SCC23 | SCC 23: Amendment to GCC Clause 8 | SCC23 · Amendment to GCC Clause 8 |
| Sub-Clause 8.4 和 Extension | 8.4 | Sub-Clause 8.4: Extension | FIDIC 8.4 · Extension |
| 第12条 和 工程变更 | 12 | 第12条：工程变更 | 合同A 12 · 工程变更 |
| Clause 12 无实质标题 | 12 | Clause 12 | GCC 12 |
| Article 15 和 Termination | 15 | Article 15: Termination | EX 15 · Article 15: Termination |
| Schedule 1 和 Rates | SCHEDULE-01 | Schedule 1: Rates | EX SCHEDULE-01 · Schedule 1: Rates |

- Clause、Sub-Clause、Article、第…条等纯类型标志可从键中分离，前提是范围内仍唯一。条文层级依原文，独立的 8.4 保留，所属子款与表格内编号留在原条。保留 01、1.1、1.10、3A、3B、A-01、括号、大小写等区别，不转数值。中文数字不得擅自改写。
- 原文编号本有 SCC、PC、Z 等前缀时保留，仅合并明确的前缀与数字间排版空格，如 PC 2A → PC2A。不能因标签叫 SCC 就为原始数字编号加前缀。键中若存在不安全字符或特殊空格、同一范围重号、多个范围映射到同一键，先列源位置和映射供用户确认。序列化前检查条目数和唯一性，避免字典覆盖。
- 同一合同有 1 和 SCC1、大小写差异、全半角或中文数字等情况可能产生相同引用别名。检查每个歧义引用的实际落点，禁止自行合并。附表单建用 SCHEDULE-01 等稳定技术键，保留附表原标识、标题及内部编号。同一表内明确带 above/below 的点号引用可用唯一完整编号开头的段落实测。

## 标题与显示

正文标题和默认书签采用完整 title。标题已有自身编号时不再前置。保留原有清晰分隔，如 3. Assignment 或 8.4 – Extension。编号与名称由换行、分栏、缩进或空格明确分开时，英文用冒号加空格，中文用全角冒号。只整理标题排版，保留原文用词、其他条款引用、数值及译文自己的编号。未提供实质标题时不概括正文。Not used、Deleted、Reserved 等按原件保留，若只有该标记，可用原标记填 content。不得凭空补写。

当前本地程序用标签键和原编号组成图名。开头为同一编号且有冒号，或点号、顿号、中点、横线等后接空白或行尾时可去重；只有编号也可去重。可识别 Clause、Sub-Clause 和第…条等，Article、附表等未必匹配。3 months notice、3.1 与 3、SCC8 中的 GCC Clause 8 等应保留。SCC 1 Gender 在无明确分隔时可能重复。对原文疑误、特殊标记和无法识别的前缀，保留原貌并说明。不要为消除警告牺牲合同含义。重名标签可能带序号，图名应结合实际标签核对。

## 来源清单

以下为单条示意。清单独立于成品，sourceNumber 照抄原始编号，sourceTitle 是实质标题（无则空串），expectedTitle 是整理排版后的完整标题，graphTitle 为独立推算的可见图名。逐项检查编号和标题对应，原文有错先记录，必要时由用户确认。不能将程序的实际显示结果直接填作预期。

```json
{
  "shortName": "SCC",
  "entries": {
    "SCC1": {
      "sourceNumber": "SCC 1",
      "sourceTitle": "Typographical error",
      "sourceLocation": "p.1",
      "expectedTitle": "SCC 1: Typographical error",
      "translations": ["translation", "translation_tc"],
      "graphTitle": "SCC1 · Typographical error"
    }
  },
  "links": []
}
```

links 仅列有原文依据的关键跳转，所有编号都用字符串。同合同示例 `{"from":"3","to":"3.1"}`，跨合同 `{"from":"SCC23","to":"3","contract":"GCC"}`，附表内 `{"from":"SCHEDULE-01","item":"1.2"}`。空数组表示没有自动验收跳转。其他链接、同目标多处引用及译文链接另行抽查。旧格式 `{"1":["translation"],"SCHEDULE-01":[]}` 仍可用。
