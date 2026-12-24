'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const A=require('../skills/huawei-html-ppt/scripts/model_architecture.cjs');
const {overview,colors}=require('../skills/huawei-html-ppt/scripts/model_overview.cjs');
const sample=require('../skills/huawei-html-ppt/references/model-insight-example.json');

test('model insight draws the actual layer order, overlay, attention paths and expert counts',()=>{
  const s=overview(sample);
  assert.equal(s.profile,'model-insight');
  assert.deepEqual(s.nodes.filter(n=>n.role==='layer').map(n=>n.layerType),
    sample.stages.flatMap(stage=>stage.groups.join('').split('')));
  assert.deepEqual(s.nodes.filter(n=>n.id.startsWith('tag-')).map(n=>n.id),['tag-1','tag-7']);
  assert.equal(s.nodes.filter(n=>n.id.startsWith('expert-') && n.fill===colors.refresh).length,4);
  assert.equal(s.get('kv-global').w,3*s.get('kv-window').w);
  assert.deepEqual(s.edges.filter(e=>e.target==='mix').map(e=>e.source),['branch-0','branch-1','branch-2']);
  assert.deepEqual(s.edges.filter(e=>e.target==='sum').map(e=>e.source),['routed','shared']);
  assert.ok(A.audit(s).ok);
  const stored=A.sceneData(s);
  assert.equal(stored.profile,s.profile);
  assert.deepEqual(stored.edges.map(e=>e.points),s.edges.map(e=>s.path(e)));
  assert.ok(!Object.hasOwn(stored,'ids'));
  for(const xml of [A.svg(s),A.drawio(s)]){
    for(const term of ['Token 嵌入','96 + 32','16 层','投机解码']) assert.ok(xml.includes(term),term);
  }
});

test('a small dense model carries no sample routing, memory overlay, or draft path',()=>{
  const m={title:'Dense',scope:'结构示意',input:'Embedding',output:'Head',layerCount:5,
    types:[{id:'A',name:'GQA',color:'main'}],stages:[{label:'主干',groups:['AAAAA']}],
    attention:{title:'GQA',summary:'分组查询',branches:[{title:'Q',detail:'四个头',color:'main'},
      {title:'KV',detail:'两个头',color:'refresh'}],merge:['Attention'],output:'O'},
    ffn:{kind:'dense',title:'前馈网络',label:'Dense'}};
  const s=overview(m);
  assert.ok(A.audit(s).ok);
  assert.equal(s.nodes.filter(n=>n.role==='layer').length,5);
  assert.ok(s.edges.some(e=>e.source==='projection' && e.target==='dense'));
  assert.doesNotMatch(A.svg(s),/aux-|tag-|expert-|共享专家|TopK|L12/);
  assert.ok(!s.labels.some(l=>l.y>s.height||l.y<0));
});

test('fail early for an inconsistent layer map, overlay, count, or unreadable label',()=>{
  for(const edit of [
    m=>m.layerCount++,m=>m.stages[0].groups[0]='XU',m=>m.overlay.layers.push(24),
    m=>m.types[0].id='R',m=>m.ffn.active=100,m=>m.attention.parts[0]=0,
    m=>m.title='标题'.repeat(60),m=>m.output='输出'.repeat(50),
    m=>m.attention.branches[1].modes[0].type='Z'
  ]){
    const spec=structuredClone(sample);edit(spec);assert.throws(()=>overview(spec));
  }
});

test('missing input, output or overlay labels cannot silently render as blank nodes',()=>{
  for (const edit of [
    m=>delete m.input, m=>m.output='', m=>delete m.attention.output,
    m=>delete m.overlay.label, m=>m.stages[0].label='  ', m=>m.types[1].name=' ',
    m=>m.ffn={kind:'dense',title:'前馈网络'}
  ]) {
    const spec=structuredClone(sample);
    edit(spec);
    assert.throws(()=>overview(spec),/缺少图内文本/);
  }
});

test('the published preview matches the synthetic model spec',()=>{
  const fs=require('node:fs');
  const preview=require.resolve('../skills/huawei-html-ppt/references/model-insight-example.svg');
  assert.equal(A.svg(overview(sample)).trim(),fs.readFileSync(preview,'utf8').replace(/\r\n/g,'\n').trim());
});
