# Deck Forge

[English](README.en.md) | 中文

[![CI](https://github.com/jiefeis/deck-forge/actions/workflows/ci.yml/badge.svg)](https://github.com/jiefeis/deck-forge/actions/workflows/ci.yml)

**帮助 Claude Code、Codex 等编码代理制作演示，核对事实，并逐页检查交付文件。**

Deck Forge v1.1.0 默认从真实内容出发。需求明确时，代理直接为新稿做原创设计，沿用你指定的品牌、风格或模板。需要先审大纲或比较多个方案时，按你的要求提供。改已有 PPTX 时，代理保留原生结构，只改授权范围内的内容。

## 目录

- 它解决交付里真正会翻车的地方
- 三种工作模式
- 一次生成大致怎么走
- 安装
- 依赖
- 使用示例
- 审核与导出工具
- 项目结构
- 限制与许可

## 它解决交付里真正会翻车的地方

| 会翻车的地方 | Deck Forge 怎么做 | 规则在哪 |
| --- | --- | --- |
| **编故事**，为了填满模板凑数字、客户或结论 | 让每个结论都能追溯到材料。必要事实缺失时追问或把相关内容标为待定，保留约定的空白 | [`tracks/html-build.md`](../tracks/html-build.md) |
| **文字堆叠**，整页加粗却看不出重点 | 按内容表达归属、先后、比较和交接。需要逐字阅读或查数时，保留原文或表格 | [`tracks/html-build.md`](../tracks/html-build.md) |
| **图像误导**，用概念图证明真实事件 | 核实照片和截图的来源，标明生成的概念图，用真实数据计算图表比例 | [`tracks/html-build.md`](../tracks/html-build.md) |
| **文案空泛**，套话盖过事实 | 按受众和授权范围调整措辞，保留原意和限定语。需要时可参考客户诊断与提案的编辑示例 | [`tracks/translate-and-qa.md`](../tracks/translate-and-qa.md) |
| **改坏原文件**，丢失页序、隐藏页或母版关系 | 在副本上按授权页和属性修改。对照结构清单和允许改动的属性，复核具体对象，按需比对隐藏备份 | [`tracks/pptx-native.md`](../tracks/pptx-native.md) |
| **漏看成品**，只凭测试结果就交付 | HTML 检查裁切、越界、字体和空白页。PDF 核对无损截图，PPTX 用目标应用渲染。逐页查看最终文件 | [`scripts/audit_html_slides.py`](../scripts/audit_html_slides.py)、[`tracks/translate-and-qa.md`](../tracks/translate-and-qa.md) |

翻译、页码、字体这些看起来琐碎却常出事的地方也各有全量审计：翻译建源页 / 目标页映射并核对文本框完整性，页码查到 layout 和 master，字体解析中西文、字号、粗体和继承链。

## 三种工作模式

| 模式 | 适用任务 | 交付物 |
| --- | --- | --- |
| Generate | 从大纲、文档、图片或主题生成新演示 | 按需交付 1920×1080 HTML、无损 PDF 或 PPTX 伴生版。伴生版支持部分文字和表格编辑，SVG 图表转为图片 |
| Native edit | 新建原生演示，或在已有 PPTX 的母版、版式和主题上扩页、调整样式、翻译、润色或修复 | 保持原生结构的 PPTX |
| Audit / compare | 对比版本、顺序、翻译、字体、页码或渲染结果 | 只读报告，不修改源文件 |

```mermaid
flowchart LR
    A[输入材料或 PPTX] --> B{选择模式}
    B -->|Generate| C[按真实内容设计 → 制作 16:9 HTML]
    C --> D[审计 + 逐页看 → 交付 HTML / PDF，按需制作可编辑 PPTX 伴生版]
    B -->|Native edit| E[冻结页面和属性范围]
    E --> F[原生 PPTX 修改]
    F --> G[结构 + 属性 + 像素验证]
    B -->|Audit| H[只读清单与差异报告]
```

已有 PPTX 要保留可编辑对象或原母版，走 Native edit。PPTX 只提供素材、交付 HTML 或 PDF，走 Generate。只要差异报告，走 Audit。原件用途或交付格式含糊且会影响后续编辑时，先确认。

## 一次生成大致怎么走

1. **从材料开始。** 需求明确就直接做。核对每项主张的来源、单位、时间和限定语，按实际内容调整页数。
2. **设计真实页面。** 选一页最能检验设计的内容，边排版边完善论证。你要求先审大纲时，按约定提交。关键结论未定时，先请你决定。
3. **按需探索。** 需要模板或探索风格时，可查 12 套预设和 34 套 HTML 模板。指定了模板就直接用。你要比较方案时，按指定数量提供预览。论证、配图和文案等设计参考也可按需查阅。
4. **制作 HTML。** 可以自写布局或使用随附的示例，按需加入翻页控制器。导出时，每个 `.slide` 都要能在 1920×1080 视口完整、稳定地单独显示。单文件交付时内嵌所需资源，多文件交付时附带本地资源。
5. **检查交付文件。** 审计并逐页查看最终渲染，实测所需交互。按要求导出 PDF 或 PPTX 伴生版，分别核对成品和可编辑范围。

**后续改字可选。** 只有允许重写整份 HTML 时，才在副本上用 `edit_texts.py`。它把静态 HTML 中支持的文本叶子节点（如标题、段落、表格单元格）提取到 Markdown。提取时就会添加标识并重写 HTML。写回后核对覆盖范围，重新验证并按需导出。局部修改直接改指定位置。

从 [`SKILL.md`](../SKILL.md) 进入。HTML 的导出要求和检查步骤见 [`tracks/html-build.md`](../tracks/html-build.md)。

## 安装

从[最新发布](https://github.com/jiefeis/deck-forge/releases/latest)下载 **deck-forge.zip**。将其中的 `deck-forge/` 解压到技能目录；支持技能 ZIP 导入的平台可以直接上传。需要测试、评测场景与示例的开发者可用 Git 克隆。

### Codex

```powershell
git clone https://github.com/jiefeis/deck-forge.git "$env:USERPROFILE\.agents\skills\deck-forge"
```

### Claude Code

```bash
git clone https://github.com/jiefeis/deck-forge.git ~/.claude/skills/deck-forge
```

也可以让支持 GitHub 技能安装的编码代理直接安装仓库根目录。标准入口是 [`SKILL.md`](../SKILL.md)。

若通过 GitHub ZIP 下载，解压后的目录名是 `deck-forge-main`，须重命名为 `deck-forge`——技能 name 与目录名必须一致。

## 依赖

```bash
pip install playwright img2pdf lxml python-pptx Pillow
python -m playwright install chromium
python scripts/check_env.py
```

`export_pptx.py diff` 另需 `numpy`。Windows 可使用 PowerPoint 或 WPS 渲染原生 PPTX。Linux、macOS 和 Windows 的 LibreOffice 渲染需安装 LibreOffice，并运行 `pip install pypdfium2`。大多数 OOXML 审核脚本只依赖 Python 标准库；Pillow 用于像素审计和 contact sheet。

## 使用示例

可以直接对代理说：

```text
使用 deck-forge，把这份会议纪要做成 16:9 的顾问汇报，沿用公司品牌色，交付 HTML 和无损 PDF。
```

```text
使用 deck-forge，这页文字太堆了：先认出里面的归属和先后关系，再决定怎么画，不要再拆成卡片。
```

```text
使用 deck-forge，参考客户提案的编辑示例，把这份演示里的套话改得具体一些，版式和事实不动。
```

```text
使用 deck-forge，把这份 PPTX 的第 5、8 页改成参考页的配色和字体。
只允许改背景、颜色和字体，其他页面和对象位置必须保持不变。
```

```text
使用 deck-forge，逐页核对中英文 PPTX 的翻译、文本框完整性和文字溢出。
以中文版为准，只修改英文文本框。
```

```text
使用 deck-forge，把刚生成的 HTML deck 变成能改字的 PPTX。
```

## 审核与导出工具

```bash
# 需要探索 HTML 模板时，列出简表或按标识查看完整元数据。
python scripts/list_templates.py
python scripts/list_templates.py coral grove

# 预检记录原件信息。验证命令另存报告、逐页图片和拼图，分别使用新目录。
python scripts/forge.py preflight before.pptx --out baseline
python scripts/forge.py verify-html deck/index.html --out html-qa
python scripts/forge.py verify-pptx after.pptx --source before.pptx --scope scope.json --out native-qa
python scripts/native_charts.py inspect before.pptx
python scripts/native_charts.py apply before.pptx chart-edits.json after.pptx

# 整包翻译：在导出的 JSON 中填写 target，再从同一份源稿生成译稿。
python scripts/translate_pptx.py extract before.pptx translation.json
python scripts/translate_pptx.py apply before.pptx translation.json translated.pptx

# 生成的 HTML deck：导出前确定性审计；无损 PDF；可编辑 PPTX；改字回流
python scripts/audit_html_slides.py deck/index.html
python scripts/export_pdf.py deck/index.html deck/deck.pdf
python scripts/export_pptx.py build deck/index.html deck/deck.pptx

# 仅用于获准整稿重写的副本。编辑 Markdown 时保留标识，写回后重新验证和导出。
python scripts/edit_texts.py extract deck/index.html
python scripts/edit_texts.py apply deck/index.html deck/index.texts.md

# 原生 PPTX：真实顺序、隐藏页、共享部件和翻译结构
python scripts/audit_pptx_structure.py manifest deck.pptx
python scripts/audit_pptx_structure.py compare before.pptx after.pptx

# 属性级最小改动、隐藏备份身份、页码和字体
python scripts/audit_pptx_properties.py before.pptx after.pptx --scope scope.json
python scripts/audit_pptx_backups.py source.pptx final.pptx --map 3:50
python scripts/audit_pptx_page_numbers.py deck.pptx
python scripts/audit_pptx_typography.py deck.pptx

# 在开发用 Git 仓库中执行
python scripts/run_self_checks.py
python tools/package_skill.py --ref HEAD --output deck-forge.zip
```

## 项目结构

```text
SKILL.md                 根据交付需求选择起始指南
agents/                  技能在代理界面中的名称、简介和默认提示
tracks/                  HTML 制作、原生 PPTX 修改、翻译与验收
assets/                  可选的 HTML 骨架、设计参考、预设和模板
scripts/                 生成、原生图表读写、渲染与审计

开发用 Git 仓库另含
examples/                 四个完整示例
tests/ 和 evals/          可执行回归和行为评测场景
tools/package_skill.py    从指定提交构建安装 ZIP
```

## 限制与许可

- PowerPoint、WPS 和 LibreOffice 的字体替换可能不同，最终仍需用目标应用渲染。
- 截图 PDF 清晰但正文通常不可选择；要改字请回到 HTML 或用 `export_pptx.py` 出 PPTX。
- `evals/` 是维护者手动跑的行为探针，不在 CI 里；技能对代理行为的实际改善幅度尚未做独立评测，单次案例不能证明普遍效果。
- Deck Forge 不会自动赋予输入素材的再发布权；用户仍需确认图片、字体和客户材料的许可。

Deck Forge 采用 [MIT License](../LICENSE)。第三方 MIT 组件及署名见 [`THIRD_PARTY_NOTICES.md`](../THIRD_PARTY_NOTICES.md)。
