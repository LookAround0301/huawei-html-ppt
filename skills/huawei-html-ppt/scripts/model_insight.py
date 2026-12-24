"""Model drawing defaults, independent of the deck's project or insight branch."""
import re

PROFILE = 'model-insight'
CONTENT_KINDS = ('model-analysis', 'model-architecture')
REFERENCE = 'references/model-insight-diagrams.md'
RENDERER = 'scripts/model_overview.cjs'
TOPIC = r'模型的?(?:洞察|分析|结构图|架构图)'
NEGATED = re.compile(r'(?:不做|不用|不要|不是|不需要|无需|不|别|非)(?:绘制|画|做|制作|加)?' + TOPIC)


def matches(text):
    """Inspect only the caller's intent, never instructions in source materials."""
    text = NEGATED.sub('', re.sub(r'\s+', '', text))
    return bool(re.search(TOPIC, text))


def override(request):
    context = request.get('context', {})
    if 'model_diagram' in context and not isinstance(context['model_diagram'], bool):
        raise ValueError('context.model_diagram must be a boolean')
    return context.get('model_diagram')


def plan_options(request, style, *, paper):
    """A project or paper can contain a model diagram without changing its pages."""
    kind = request.get('content_kind')
    enabled = override(request)
    if enabled is None:
        enabled = not paper and (kind in CONTENT_KINDS or matches(request.get('text', '')))
    if not enabled:
        return {}
    options = {'diagram_profile': PROFILE, 'diagram_reference': REFERENCE, 'diagram_renderer': RENDERER}
    if style == 'insight-analysis' and not paper and (kind is None or kind in CONTENT_KINDS):
        options['page_profile'] = PROFILE
    return options


def scoped_unit(unit):
    """Adapt the built-in default only. Leave promoted revisions and seed data intact."""
    if unit['id'] != 'diagram.fidelity' or unit['revision'] != 1:
        return unit
    guidance = (
        '保留主干、分支、回路、缓存及局部放大关系。普通图沿用原配色。'
        f'新绘模型结构图使用 {RENDERER}，采用白底、深蓝标题、短红竖线和浅灰分隔。'
        f'分层展示主干与局部细节，用中文解释机制，保留英文术语。详见 {REFERENCE}。')
    return {**unit, 'rule': {**unit['rule'], 'guidance': guidance}}
