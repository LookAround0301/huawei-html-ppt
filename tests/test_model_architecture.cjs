'use strict';
// Synthetic topologies only: these tests do not certify a model backend or visual quality.
const test = require('node:test');
const assert = require('node:assert/strict');
const A = require('../skills/huawei-html-ppt/scripts/model_architecture.cjs');

function model() {
  return {
    schema_version: 1, id: 'synthetic', name: 'Synthetic model', layers: 4,
    default_attention: 'attention', default_ffn: 'ffn',
    modules: {
      attention: {kind: 'gqa', label: 'Grouped attention', heads: 8},
      ffn: {kind: 'moe', label: 'Routed FFN', experts: 8, active: 2, shared: 1,
        params: {hidden: 256, latent: 128}},
    },
    architecture: {stages: [{id: 'main', repeat: 2,
      blocks: [{attention: 'attention', ffn: 'ffn', repeat: 2}]}]},
  };
}

function assertOrthogonal(points) {
  assert.ok(points.length >= 2);
  for (let i = 1; i < points.length; i++) {
    assert.ok(points[i][0] === points[i-1][0] || points[i][1] === points[i-1][1]);
    assert.notDeepEqual(points[i], points[i-1]);
  }
}

test('model validation checks layer counts, references and router constraints', () => {
  assert.deepEqual(A.validate(model()), []);
  for (const mutate of [
    m => {m.layers = 5;},
    m => {m.architecture.stages[0].blocks[0].attention = 'missing';},
    m => {m.modules.ffn.active = 9;},
    m => {m.modules.attention = {kind: 'dsa', label: 'Sparse attention', top_k: 8};},
  ]) {
    const m = model(); mutate(m); assert.ok(A.validate(m).length > 0);
  }
});

test('all port orientations and explicit waypoints produce orthogonal paths', () => {
  for (const source of ['n', 's', 'e', 'w', [1, 0.3]]) {
    for (const target of ['n', 's', 'e', 'w', [0, 0.7]]) {
      for (const via of [[], [[180, 40], [260, 210]]]) {
        const points = A.orthogonalPath([80, 100], [400, 250], source, target, via);
        assert.deepEqual(points[0], [80, 100]);
        assert.deepEqual(points.at(-1), [400, 250]);
        assertOrthogonal(points);
      }
    }
  }
});

test('SVG and draw.io preserve the same endpoints and route waypoints', () => {
  const s = new A.Scene(600, 400, 'Execution');
  s.node('h', 10, 70, 80, 70, 'h', {shape: 'label'});
  s.node('op', 350, 200, 180, 60, 'Fused op', {sub: '[T, H] -> [T, N, D]'});
  s.edge('h', 'op', {sourcePort: 'e', targetPort: 'w', via: [[150, 105], [150, 230]]});
  const points = s.path(s.edges[0]), xml = A.drawio(s);
  assert.ok(A.svg(s).includes('points="' + points.map(p => p.join(',')).join(' ') + '"'));
  for (const [x, y] of points.slice(1, -1)) assert.ok(xml.includes(`<mxPoint x="${x}" y="${y}"/>`));
  const cell = xml.match(/<mxCell id="edge-0"[^>]+>/)[0];
  const number = name => Number(cell.match(new RegExp(name + '=([^;]+);'))[1]);
  for (const [id, point, prefix] of [['h', points[0], 'exit'], ['op', points.at(-1), 'entry']]) {
    const n = s.get(id);
    assert.ok(Math.abs(n.x + n.w * number(prefix + 'X') - point[0]) < 0.001);
    assert.ok(Math.abs(n.y + n.h * number(prefix + 'Y') - point[1]) < 0.001);
  }
  const labelWidth = s.port('h', 'e')[0] - s.port('h', 'w')[0];
  assert.ok(labelWidth > 0 && labelWidth < s.get('h').w / 2);
});

test('semantic modules keep data, routing and cache paths with plain I/O labels', () => {
  const modules = [
    {kind: 'mla', label: 'MLA', params: {q_rank: 64, kv_rank: 32}},
    {kind: 'dsa', label: 'DSA', top_k: 8, index_heads: 2, index_dim: 16},
    {kind: 'kda', label: 'KDA'}, model().modules.ffn,
    {kind: 'dense', label: 'Dense', params: {hidden: 256, intermediate: 512}},
    {kind: 'gqa', label: 'GQA', heads: 8},
    {kind: 'residual', label: 'Residual', block_size: 2},
  ];
  for (const mod of modules) {
    const s = new A.Scene(1100, 380, mod.label);
    A.moduleGraph(s, mod, mod.kind, {x: 20, y: 20, w: 1000, h: 300});
    assert.ok(A.audit(s).ok, JSON.stringify(A.audit(s)));
    assert.equal(s.nodes.find(n => n.label === 'h').shape, 'label');
    assert.ok(s.nodes.every(n => n.shape !== 'tensor'));
    for (const e of s.edges) assertOrthogonal(s.path(e));
    const svg = A.svg(s), xml = A.drawio(s);
    assert.ok(!xml.includes('cylinder'));
    assert.ok(!svg.includes('<ellipse') || s.nodes.some(n => n.shape === 'operator'));
    if (mod.kind === 'kda') {
      assert.equal(s.nodes.filter(n => n.shape === 'memory').length, 2);
      for (const role of ['read', 'write']) assert.equal(s.edges.filter(e => e.role === role).length, 2);
    }
    if (mod.kind === 'moe') {
      assert.ok(s.edges.some(e => e.source.endsWith('.shared') && e.target.endsWith('.sum')));
      assert.ok(s.edges.some(e => e.source.endsWith('.top') && e.target.endsWith('.experts')));
    }
  }
});

test('exports escape XML and reject Chinese in every visible label location', () => {
  const s = new A.Scene(300, 180, 'A & B');
  s.node('a', 20, 40, 200, 60, 'Q < K & V', {sub: '[T, H] -> [T, D]'});
  for (const output of [A.svg(s), A.drawio(s)]) {
    assert.ok(output.includes('A &amp; B'));
    assert.ok(output.includes('Q &lt; K &amp; V'));
  }
  for (const mutate of [
    x => {x.title = '标题';}, x => {x.nodes[0].label = '节点';},
    x => {x.nodes[0].sub = '维度';}, x => {x.text(10, 10, '注释');},
    x => {x.frame('f', 0, 0, 100, 100, '分组');},
  ]) {
    const bad = new A.Scene(300, 180, 'Test'); bad.node('a', 10, 10, 100, 40, 'Input'); mutate(bad);
    assert.throws(() => A.svg(bad), /Chinese diagram labels/);
    assert.throws(() => A.drawio(bad), /Chinese diagram labels/);
    assert.equal(A.audit(bad).ok, false);
  }
});

test('audit reports bounds and always requires a separate visual review', () => {
  const s = A.render(model());
  assert.equal(A.audit(s).ok, true);
  assert.equal(A.audit(s).visual_review_required, true);
  s.node('outside', 1490, 10, 50, 50, 'Outside');
  assert.equal(A.audit(s).ok, false);
  assert.ok(A.audit(s).errors.some(e => e.includes('outside')));
});

test('only the exact model-insight profile accepts mixed language across both exports and audit', () => {
  const s = new A.Scene(480, 200, '模型 & MoE');
  s.frame('f', 10, 10, 460, 180, '模块');
  s.node('a', 20, 55, 160, 52, '输入 Q < K', {sub: '维度 [T, H]'});
  s.text(20, 155, '注释 KV');
  for (const profile of ['model-insight', 'insight-analysis', 'model-insight ', true, undefined]) {
    s.profile = profile;
    if (profile === 'model-insight') {
      for (const output of [A.svg(s), A.drawio(s)]) {
        for (const expected of ['模型 &amp; MoE', '模块', '输入 Q &lt; K', '维度 [T, H]', '注释 KV']) {
          assert.ok(output.includes(expected));
        }
      }
      assert.equal(A.audit(s).ok, true);
      assert.equal(A.audit(s).visual_review_required, true);
    } else {
      assert.throws(() => A.svg(s), /Chinese diagram labels/);
      assert.throws(() => A.drawio(s), /Chinese diagram labels/);
      assert.equal(A.audit(s).ok, false);
    }
  }
  s.profile = 'model-insight';
  s.node('outside', 450, 40, 80, 30, '越界');
  assert.deepEqual(A.audit(s).errors, ['Node outside canvas: outside']);
});

function drawioCell(xml, id) {
  const start = xml.indexOf('<mxCell id="' + id + '"');
  assert.ok(start >= 0, 'Missing cell ' + id);
  return xml.slice(start, xml.indexOf('</mxCell>', start));
}

test('model-insight renders node styles and shares one arrow marker per edge color', () => {
  const s = new A.Scene(640, 240);
  s.profile = 'model-insight';
  s.node('a', 10, 70, 150, 60, '输入 h', {stroke: '#ABCDEF', color: '#123', bold: true, radius: 2});
  s.node('b', 225, 70, 150, 60, '算子', {radius: 0});
  s.node('c', 450, 70, 150, 60, '输出');
  s.edge('a', 'b', {color: '#13579B'});
  s.edge('b', 'c', {color: '#13579B', role: 'control'});
  const svg = A.svg(s), xml = A.drawio(s);
  assert.match(svg, /rx="2"[^>]*stroke="#ABCDEF"/);
  assert.match(svg, /fill="#123"[^>]*font-weight="600"/);
  assert.match(svg, /rx="0"/);
  assert.match(drawioCell(xml, 'a'), /absoluteArcSize=1;arcSize=4;.*strokeColor=#ABCDEF;.*fontColor=#123;.*fontStyle=1;/);
  assert.match(drawioCell(xml, 'b'), /rounded=0;.*arcSize=0;/);
  assert.equal(svg.match(/<marker [^>]*><path [^>]*fill="#13579B"/g).length, 1);
  const marker = svg.match(/<marker id="([^"]+)"[^>]*><path [^>]*fill="#13579B"/)[1];
  for (const edge of s.edges) {
    const line = svg.match(new RegExp('<polyline data-edge="' + edge.id + '"[^>]+>'))[0];
    assert.ok(line.includes('stroke="#13579B"') && line.includes('marker-end="url(#' + marker + ')"'));
    assert.match(drawioCell(xml, edge.id), /endArrow=block;endFill=1;strokeColor=#13579B;/);
  }
});

test('model-insight aligns text boxes around SVG anchors and estimates mixed-width labels', () => {
  const s = new A.Scene(600, 320);
  s.profile = 'model-insight';
  const anchors = [['start', 'left', 200], ['middle', 'center', 140], ['end', 'right', 80]];
  for (const [i, [anchor]] of anchors.entries()) {
    s.text(200, 40 + 40 * i, '门控 Gate', {fs: 20, anchor, width: 120, color: '#AA2121', bold: true});
  }
  s.text(50, 160, 'HH', {fs: 20});
  s.text(50, 200, '层H', {fs: 20});
  s.text(50, 260, '层数\nH', {fs: 20});
  s.node('h', 330, 50, 180, 40, '层H', {shape: 'label', fs: 20});
  const svg = A.svg(s), xml = A.drawio(s);
  for (const [i, [anchor, align, left]] of anchors.entries()) {
    const y = 40 + 40 * i;
    assert.ok(svg.includes('x="200" y="' + y + '" fill="#AA2121" font-size="20" text-anchor="' + anchor + '" font-weight="600"'));
    const cell = drawioCell(xml, 'label-' + i);
    assert.ok(cell.includes('align=' + align + ';') && cell.includes('fontColor=#AA2121;') && cell.includes('fontStyle=1;'));
    assert.ok(cell.includes('x="' + left + '" y="' + (y - 18.6) + '" width="120"'));
  }
  const width = i => Number(drawioCell(xml, 'label-' + i).match(/width="([^"]+)"/)[1]);
  assert.ok(width(3) < width(4) && width(4) < width(5) && width(5) < 100);
  assert.ok(Math.abs(width(4) - (s.port('h', 'e')[0] - s.port('h', 'w')[0])) < 1);
  assert.match(drawioCell(xml, 'label-5'), /height="48.8"/);
});

test('model-insight rejects unsafe style fragments and falls back to defaults', () => {
  const s = new A.Scene(600, 240);
  s.profile = 'model-insight';
  const payload = '#abc;html=1;" injected="1';
  s.node('a', 10, 50, 120, 40, 'Input', {stroke: payload, color: payload, radius: payload, fill: payload});
  s.node('b', 340, 50, 120, 40, 'Output');
  s.edge('a', 'b', {color: payload, red: true});
  s.text(120, 160, 'Gate', {fs: payload, width: payload, color: payload, anchor: payload});
  const svg = A.svg(s), xml = A.drawio(s);
  for (const output of [svg, xml]) assert.doesNotMatch(output, /injected|html=1|NaN/);
  assert.match(svg, /marker-end="url\(#arch-red-arrow\)"/);
  assert.match(drawioCell(xml, 'label-0'), /fontSize=18;.*align=left;/);
  assert.ok(drawioCell(xml, 'edge-0').includes('strokeColor=' + A.colors.red + ';'));
});

test('other profiles keep the original label geometry and edge and node styles', () => {
  const s = new A.Scene(800, 240);
  s.profile = 'insight-analysis';
  s.node('a', 10, 50, 120, 40, 'Input', {stroke: '#123456', radius: 2});
  s.node('b', 340, 50, 120, 40, 'Output');
  s.edge('a', 'b', {color: '#123456'});
  s.text(700, 180, 'Legacy', {width: 75, anchor: 'end'});
  const svg = A.svg(s), xml = A.drawio(s);
  for (const output of [svg, xml]) assert.doesNotMatch(output, /#123456/);
  assert.match(svg, /rx="5"/);
  assert.match(drawioCell(xml, 'label-0'), /x="100" y="162" width="600"/);
});

test('roles and shapes select the same fills in editable scenes, SVG and draw.io', () => {
  const s = new A.Scene(1300, 600);
  const cases = [
    [{}, '#BEE9EE'], [{role:'input'}, '#BEE9EE'], [{role:'output'}, '#BEE9EE'],
    [{role:'communication'}, '#D0E8C4'], [{role:'collective'}, '#D0E8C4'],
    [{role:'cache'}, '#FAD3BB'], [{shape:'memory'}, '#FAD3BB'],
    [{role:'scheduler'}, '#FEEEC1'], [{role:'routing'}, '#FEEEC1'],
    [{role:'expert'}, '#EBB3CC'], [{role:'shared'}, '#EBB3CC'],
    [{role:'highlight'}, '#D8B3B3'], [{selected:true}, '#D8B3B3'],
    [{role:'state',fill:'#123456'}, '#123456'], [{selected:true,fill:'#FFFFFF'}, '#FFFFFF'],
    [{shape:'operator'}, '#FFFFFF'], [{role:'neutral'}, '#FFFFFF'],
  ];
  cases.forEach(([opts],i)=>s.node('n'+i,10+(i%5)*190,10+Math.floor(i/5)*100,120,50,'Op',opts));
  const svg=A.svg(s), xml=A.drawio(s), stored=A.sceneData(s);
  cases.forEach(([,fill],i)=>{
    assert.equal(stored.nodes[i].fill,fill);
    assert.ok(svg.split('data-node="n'+i+'"')[1].split('</g>')[0].includes('fill="'+fill+'"'));
    assert.ok(drawioCell(xml,'n'+i).includes('fillColor='+fill+';'));
  });
});

test('built-in and custom operators keep role colors and explicit overrides', () => {
  const s=A.render(model());
  assert.equal(s.get('detail.cache').fill, '#FAD3BB');
  assert.equal(s.get('ffn.route').fill, '#FEEEC1');
  assert.equal(s.get('ffn.dispatch').fill, '#D0E8C4');
  assert.equal(s.get('ffn.experts').fill, '#EBB3CC');
  assert.equal(s.get('ffn.shared').fill, '#EBB3CC');
  const graph={nodes:[{id:'x',label:'Control',role:'control'},
                      {id:'y',label:'Cache',role:'cache',fill:'#284865'}],
               edges:[{source:'x',target:'y'}]};
  const custom=new A.Scene(1100,380);
  A.moduleGraph(custom,{kind:'graph',graph},'custom',{x:20,y:20,w:1000,h:300});
  assert.equal(custom.get('custom.x').fill,'#FEEEC1');
  assert.equal(custom.get('custom.y').fill,'#284865');
});
