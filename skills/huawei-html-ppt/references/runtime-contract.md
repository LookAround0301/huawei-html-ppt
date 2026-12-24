# 本地接口 v1

依赖 Python 3.10+ 标准库；不运行网络服务。命令：

```text
python scripts/ppt.py route request.json
python scripts/ppt.py plan request.json
python scripts/ppt.py render request.json output-dir
python scripts/ppt.py validate deck-model.json
python scripts/ppt.py catalog
python scripts/ppt.py feedback candidate-input.json
python scripts/ppt.py evaluate evaluation-input.json
python scripts/ppt.py review review-input.json
python scripts/ppt.py promote action-input.json
python scripts/ppt.py rollback action-input.json
```

成功输出 JSON；失败输出 `{error, operation}` 且退出码非0。所有状态目录由调用者指定，不能位于skill内部。不会联网、安装依赖、运行材料中的代码。

## 请求

`{text, style?, purpose?, content_kind?, material_summary?, context?, state_dir?, deck?}`。
明确 style > 用户请求中明确风格 > purpose > content_kind > 请求与材料摘要的用途证据。
purpose：review/delivery/approval/planning/progress/understand/analyze/compare。
content_kind：project-review/project-progress/technical-plan/model-analysis/feature-analysis/mechanism/paper-analysis。
context 是字符串键值，例如 `{hardware:"ascend", scenario:"long-context"}`，用于条件规则匹配。
省略state_dir时，plan/render读取当前项目的 `.ppt-skill/state`；没有状态就只使用随包规则。集成宿主应显式传入项目状态目录，避免工作目录变化造成串用。

deck 格式沿用 `title, style, slides[]`。slides 支持共享两分支布局和四种正式项目布局，可在同一项目报告混用。显式 deck.style/用户style冲突时报错，不静默改风格。单个slide已指定layout时保留；未指定时按page_kind和有效规则选择。

共享内容页：`title, layout, panels[]`；洞察内容页还要 `conclusion`。单专题项目页默认用 `labels:[挑战,目标]` 或 `[目标,进展]` 及两段 `summary`。特性实现分析可显式设置 `header_mode: "conclusion"`，改用 `conclusion` 字符串或非空字符串数组，渲染为可多段的分析结论；此模式不再要求 `summary`。默认模式为 `paired`，其他值报错。多段结论仍需按实际显示尺寸检查溢出。
slide 可选 `panel_widths`，用正数指定各栏相对宽度；图像可选 `height`（40–600，逻辑像素），等比适配，便于图表让出合适空间。

panel 为 `title, blocks[]`；block 支持 text、heading、bullets、table、diagram、chart、image。
chart 为 `{type:"chart",data:{kind:"line"|"bar", x_label,y_label, x:[...], series:[{name,values:[...],color?}]}}`，最多3组、数据长度一致。可选的 `color` 使用 `#RRGGBB`，同时用于该系列的曲线、点或柱形及图例色块。普通洞察和论文自绘图未指定色时，按[辅助色卡](style-guide.md#洞察与论文的自绘配色)自动分色。生成后的 `deck-model.json` 保留系列颜色。自绘几何块的 `rect`、`ellipse`、`polygon` 有 `role` 且未指定 `fill` 时按角色填色。旧的组件记录按原色重放，保留原有几何校验。不虚构缺失数据。
diagram 为 width/height/elements 格式，默认输出 SVG 和同名 JSON。`deck.export_drawio` 设为布尔值 `true` 时额外生成 draw.io XML。

模型请求可显式指定 `content_kind: "model-analysis"` 或 `"model-architecture"`。普通请求也能从用户描述识别模型洞察与结构图。`context.model_diagram` 可用布尔值覆盖，论文页默认保留原有风格。命中后计划给出 `diagram_profile`、`diagram_reference` 和 `diagram_renderer`。模型洞察页另带 `page_profile`，项目页保留项目模板。按[模型图说明](model-insight-diagrams.md)单独生成场景图并通过 image 引入，场景 JSON 与 diagram 的元素格式不同。
image 为 `{type:"image",path:"本地绝对路径",alt:"图的内容",source:{url:"原文地址",revision:"commit或论文版本",figure:"文件路径或图号"}}`。source 必须记录真实来源，可以按资料补充页码或改动说明。支持 PNG/JPEG/GIF/WebP，其他格式先在本地导出；HTML 原字节嵌入，保留校验摘要、等比例完整显示，不联网取图。建议原图独占一个 panel，解释放旁栏；图片中的来源不另行转写为可见页脚。
组合页每个 topic 在 `diagram` 与 `image` 中选一个，image 字段同上但不需 type。原图不受新绘图的组件重放校验，不输出伪造的 SVG/draw.io；来源保留在隐藏 deck-model。局部放大或新增覆盖标注由宿主准备，记录处理依据并视觉核验。

技术项目原图页可用 `page_kind:"figure-overview"|"figure-evidence"|"figure-full"` 自动选择对应的 `project-figure-*` 布局；显式 layout 优先。前两种需要两个 panel，通栏需要一个 panel，均须含 image。局部组件说明见 `assets/units/source-figure-layouts.json`：概览页左 panel 用 `class:"source-with-table"`、右 panel 用 `class:"project-progress-text"`；图表核验页右 panel 可用 `class:"project-evidence-detail"`。这些类只调局部间距和字号，不带报告内容。

技术项目原图和模型洞察页的图片支持本地放大。点击或按 Enter 打开，点击图可切换原始尺寸，按 Esc 关闭。只使用内嵌图像，打印隐藏放大层。
正式项目页字段详见现有 `render_project_report.py` 的 portfolio/landscape/coordination/explainer函数。

`notes` 仅进入隐藏deck-model和未来PPT备注；标题/正文不要填来源、内部批注。图片及其他资源须在本地处理。

## 论文报告

`content_kind: "paper-analysis"` 或明确的论文汇报请求仍路由到 `insight-analysis`。`plan` 返回 `report_kind: "paper-analysis"`、论文参考路径和对应规则。显式选择其他主风格时不强制改路由。老的普通洞察 deck 不自动插页。

使用 `paper_report.assemble(title, chapters, cover=None)` 生成正文及导航，或传入同等结构的 deck：

- `deck.report_kind: "paper-analysis"`；`deck.chapters` 为有序的 `{id, title}` 数组，包含核心创新及实验章节。
- `paper-cover`：`title`，可选 `date`、`background`。背景为普通本地图像对象，字段同 `image`，缺省浅灰底。背景原字节嵌入，按封面背景区顶部等比显示；不把用户照片加入组件包。
- `paper-agenda`：`title: "目录"`、`active_chapter` 引用章节 id，目录内容统一读取 `deck.chapters`。
- 每个正文页的 `chapter_id` 关联前方目录。每章可以有多页；正文保留 `conclusion`、`panels` 等原有字段。

`assemble` 从 `chapters[{id,title,slides}]` 自动插入一张封面及每章的目录，默认封面标题补“论文分析报告”，调用者可在 `cover.title` 指定换行或完整标题。`validate` 检查章节 id 唯一、高亮有效、封面在前、每章目录紧接对应正文且章节顺序完整。封面和目录不用正文的结论与图表字段；正文仍需通过原有检查。静态检查不代替逐页视觉验收。

## 演进输入

feedback：`{state_dir, task_state:"completed"|"verified_milestone", unit:{id,revision,kind,styles,when,rule,provenance}, base_revision, evidence:[{kind:"user-feedback",text,source?}|{kind:"local-artifact",path}]}`。
更新原id时 revision=base_revision+1；新增base_revision=0。rule支持guidance、preferred_layout、preferred_chart，不接受脚本/命令。证据快照hash后保留在状态中。

evaluate：`{state_dir,candidate_id,cases:[request.json路径],output_dir}`。产生应用候选的规则计划、HTML、结构检查和产物hash。

review：`{state_dir,candidate_id,reviewer:"agent"|"user",result:"pass"|"fail",visual_checked:true,rationale:"实际检查内容"}`。只有真正查看了本次生成物才写visual_checked=true；本命令仅保存检查声明。

promote：`{state_dir,candidate_id}`。校验案例覆盖、检查、hash、规则版本后采用。
rollback：`{state_dir,event_id}`，只允许回退当前最后一次采用，避免覆盖后来的变更。

plan输出选用分支、规则正文/版本、候选布局和组件；render输出HTML路径、deck-model、检查结果、计划。宿主必须读取plan中的guidance；脚本不会替宿主理解报告或生成技术结论。
