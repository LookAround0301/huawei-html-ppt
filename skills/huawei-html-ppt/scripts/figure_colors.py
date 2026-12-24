"""Semantic tints and series colors for newly drawn figures, not source images."""
from copy import deepcopy

# Light fills are paired with a darker ink for small marks on a white canvas.
SWATCHES = {
    'compute':       ('#BEE9EE', '#167B88'),
    'storage':       ('#FAD3BB', '#A84512'),
    'communication': ('#D0E8C4', '#407528'),
    'control':       ('#FEEEC1', '#896300'),
    'expert':        ('#EBB3CC', '#C40054'),
    'highlight':     ('#D8B3B3', '#7F0001'),
}
ALIASES = {
    'input': 'compute', 'output': 'compute', 'tensor': 'compute', 'merge': 'compute',
    'cache': 'storage', 'state': 'storage', 'memory': 'storage', 'kv': 'storage',
    'collective': 'communication', 'comm': 'communication', 'exchange': 'communication',
    'dispatch': 'communication', 'combine': 'communication',
    'scheduler': 'control', 'router': 'control', 'routing': 'control',
    'shared': 'expert', 'experts': 'expert', 'change': 'highlight',
}
SERIES = tuple(ink for _, ink in SWATCHES.values())


def tint(role, fallback='#FFFFFF'):
    key = str(role).strip().lower()
    return SWATCHES.get(ALIASES.get(key, key), (fallback,))[0]


def series_colors(series, history=None):
    """Explicit colors win. Retain known names across panels, even if reordered."""
    known = {} if history is None else history
    colors = [s.get('color') for s in series]
    names = [s.get('name') for s in series]
    used = {c.upper() for c in colors if c}
    for i, name in enumerate(names):
        if not colors[i] and name and name in known and known[name].upper() not in used:
            colors[i] = known[name]
            used.add(colors[i].upper())
    for i, name in enumerate(names):
        if not colors[i]:
            colors[i] = next(c for c in SERIES if c not in used)
            used.add(colors[i])
        if name:
            known.setdefault(name, colors[i])
    return colors


def materialize(spec):
    """Write resolved colors to the same copy used by HTML, deck-model and PPT."""
    if spec.get('style') != 'insight-analysis':
        return spec
    result = deepcopy(spec)
    blocks = [b for slide in result['slides'] for panel in slide.get('panels', [])
              for b in panel.get('blocks', [])]
    groups = [b['data']['series'] for b in blocks if b['type'] == 'chart']
    known = {}
    for group in groups:
        for s in group:
            if s.get('color') and s.get('name'):
                known.setdefault(s['name'], s['color'])
    for group in groups:
        for s, color in zip(group, series_colors(group, known)):
            s.setdefault('color', color)
    for block in blocks:
        if block['type'] != 'diagram':
            continue
        for item in block['data']['elements']:
            if item['type'] in ('rect', 'ellipse', 'polygon') and 'role' in item and 'fill' not in item:
                item['fill'] = tint(item['role'], 'none')
    return result


def scoped_guidance(unit):
    # Keep project-specific revisions and persisted rule hashes unchanged.
    if unit['id'] != 'diagram.fidelity' or unit['revision'] != 1:
        return unit
    guidance = unit['rule']['guidance'] + (
        '普通洞察和论文自绘图按技术作用分色。计算浅青、通信浅绿、缓存浅橙、控制浅黄、专家玫红。'
        '同名数据系列跨页复用颜色。保留用户指定色、原图和专用模型总览的图例。详见 references/style-guide.md。')
    return {**unit, 'rule': {**unit['rule'], 'guidance': guidance}}
