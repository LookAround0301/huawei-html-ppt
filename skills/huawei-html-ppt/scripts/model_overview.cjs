'use strict';
// 模型结构总览。层带和单层细节共用一份类型表，图形和文本都保留为可编辑元素。
const A = require('./model_architecture.cjs');
const colors = {
  ink: '#122C46', muted: '#415D74', rule: '#CFDCE6', accent: '#B91B37', white: '#FFFFFF',
  main: '#225FA7', refresh: '#00786D', local: '#B65307', reuse: '#E1EBF3', extra: '#714FA0'
};
const {ink, muted, rule, accent, white, main, refresh, local, extra} = colors;
const tints = {main: '#EFF5FC', refresh: '#F0F8F6', local: '#FFF4E6', reuse: '#F1F5F9', extra: '#F4F1FA'};
function requireValue(ok, reason) {
  if (!ok) throw new Error(reason);
}
function list(v, lo, hi, what) {
  requireValue(Array.isArray(v) && v.length >= lo && v.length <= hi, what);
}
function color(key) {
  requireValue(Object.hasOwn(tints, key), '未知语义色 ' + key);
  return colors[key];
}
function requireText(value, field) {
  requireValue(typeof value === 'string' && value.trim(), '缺少图内文本 ' + field);
}
function fit(value,width,fs){
  requireText(value, '');
  // 先拦截明显超宽的单行，最终仍需按实际字体做视觉检查。
  const em = [...value].reduce((v, ch) => v + (/[^\x00-\xff]/u.test(ch) ? 1 : .55), 0);
  requireValue(!/[\r\n]/.test(value) && em * fs <= width * 1.04, '内容过长，请缩短标签或拆图 ' + value);
}
function words(s, x, cy, value, width, fs=22, c=ink, bold=false, anchor='start') {
  fit(value,width,fs);
  s.text(x, cy + fs * .34, value, {width, fs, color:c, bold, anchor});
}
function box(s,id,x,y,w,h,label='',fill=white,stroke=rule,opts={}) {
  if(label) fit(label,w-6,opts.fs||23);
  return s.node(id,x,y,w,h,label,{fill,stroke,radius:6,bold:true,fs:23,color:ink,...opts});
}
function mark(s,id,x,y,w,h,fill) {
  return box(s,id,x,y,w,h,'',fill,fill,{radius:0,role:'annotation'});
}
function heading(s,id,x,y,title,w,fs=29) {
  mark(s,id+'-red',x,y-fs/2,6,fs,accent);
  words(s,x+19,y,title,w-19,fs,ink,true);
}

// 一条带只表示主干。组间距表示重复单元边界，附加分支用短下划线标记。
function addLayerStrip(s, spec) {
  const {types,stages,layerCount,overlay}=spec;
  list(types,1,5,'请将主干层类型归纳到 1–5 类');
  list(stages,1,3,'主干带支持 1–3 段，更多阶段请分图');
  requireText(spec.input,'input');
  requireText(spec.output,'output');
  if (overlay) requireText(overlay.label,'overlay.label');
  const table=new Map();
  for (const t of types) {
    requireValue(typeof t.id==='string' && /^[A-Za-z0-9]$/.test(t.id) && !table.has(t.id),'层类型使用唯一的单字符代号');
    requireText(t.name,'type.name');
    table.set(t.id,{...t,fill:color(t.color),count:0});
  }
  const lanes=stages.map(stage=>{
    requireText(stage.label,'stage.label');
    list(stage.groups,1,60,'每一段至少提供一个层组');
    const ids=[];
    for (const group of stage.groups) {
      requireValue(typeof group==='string' && group.length,'空层组');
      for (const id of group) {
        requireValue(table.has(id),'未定义的层类型 '+id);
        ids.push(id);
        table.get(id).count++;
      }
    }
    return {...stage,ids};
  });
  requireValue(lanes.reduce((sum,l)=>sum+l.ids.length,0)===layerCount,'层号总数与主干层数不一致');
  requireValue([...table.values()].every(t=>t.count>0),'图例里有未使用的层类型');
  const tags=overlay ? overlay.layers : [];
  list(tags,overlay?1:0,layerCount,'附加分支层号不完整');
  requireValue(new Set(tags).size===tags.length && tags.every(i=>Number.isInteger(i)&&i>=0&&i<layerCount),'附加分支层号重复或超界');
  box(s,'input',50,148,181,72,spec.input,tints.reuse);
  box(s,'output',1689,148,181,72,spec.output,tints.reuse);
  let index=0, prev='input', x=288;
  const span=(1344-48*(lanes.length-1))/lanes.length;
  for (const stage of lanes) {
    const end=index+stage.ids.length-1;
    const w=(span-3*(stage.ids.length-1)-9*(stage.groups.length-1))/stage.ids.length;
    requireValue(w>=25,'层号太密，请用分段图或分组概览');
    words(s,x+span/2,128,stage.label+'   L'+index+'–L'+end,span,26,ink,true,'middle');
    let u=x;
    for (const group of stage.groups) {
      for (const id of group) {
        const t=table.get(id), key='layer-'+index;
        box(s,key,u,159,w,50,String(index),t.fill,t.fill,
          {fs:20,radius:3,color:t.color==='reuse'?ink:white,role:'layer',layerType:id});
        if (u===x) s.edge(prev,key);
        if (tags.includes(index)) mark(s,'tag-'+index,u+1,214,w-2,4,extra);
        prev=key; index++; u+=w+3;
      }
      u+=9;
    }
    if (stage.note) words(s,x+span/2,240,stage.note,span,21,muted,false,'middle');
    x+=span+48;
  }
  s.edge(prev,'output');
  const legend=[...table.values()].map(t=>[t.fill,t.name+' · '+t.count+' 层'+(t.action?' '+t.action:'')]);
  if (overlay) legend.push([extra,overlay.label+' · '+tags.map(i=>'L'+i).join('、')]);
  const slot=1820/legend.length;
  legend.forEach(([fill,text],i)=>{
    const key='legend-'+i, isTag=overlay && i===legend.length-1;
    mark(s,key,52+slot*i,isTag?289:281,21,isTag?4:20,fill);
    words(s,84+slot*i,291,text,slot-39,21,ink,true);
  });
  return table;
}

function attention(s,a,types) {
  requireText(a.output,'attention.output');
  list(a.branches,1,3,'详情区支持 1–3 条输入路径');
  heading(s,'attention',50,368,a.title,300);
  words(s,365,368,a.summary,949,23,muted,true);
  const {branches}=a;
  const expanded=branches.find(b=>b.modes);
  requireValue(branches.filter(b=>b.modes).length<=1,'多个复杂分支请拆图');
  const small=(392-(branches.length-1)*16-(expanded?196:0))/Math.max(1,branches.length-(expanded?1:0));
  let y=412;
  box(s,'hidden',44,582,78,52,'输入',white,white,{fs:22,role:'input'});
  box(s,'mix',898,488,214,240,'',tints.reuse,'#9AB8CF');
  list(a.merge,1,3,'需给出汇合算子及可选注释');
  if (a.parts) {
    list(a.parts,2,2,'两种位置的数量');
    const [global,windowSize]=a.parts;
    requireValue(a.parts.every(n=>Number.isSafeInteger(n)&&n>0),'各分支位置数应为正整数');
    list(a.merge,2,2,'数量图只需给出汇合名称与说明');
    words(s,1005,528,a.merge[0],200,25,ink,true,'middle');
    const span=166*global/(global+windowSize);
    mark(s,'kv-global',922,566,span,37,main);
    mark(s,'kv-window',922+span,566,166-span,37,local);
    words(s,1005,645,global+' + '+windowSize,200,27,ink,true,'middle');
    words(s,1005,697,a.merge[1],200,21,local,true,'middle');
  } else {
    a.merge.forEach((line,i)=>words(s,1005,608+65*(i-(a.merge.length-1)/2),line,201,i===0?26:22,ink,true,'middle'));
  }
  for (const [i,b] of branches.entries()) {
    const id='branch-'+i, h=branches.length===1?392:b.modes?196:small;
    const tint=color(b.color);
    box(s,id,163,y,656,h,'',b.modes?white:tints[b.color],rule);
    const cy=b.modes?y+30:y+h/2;
    words(s,184,cy,b.title,175,24,b.color==='reuse'?ink:tint,true);
    words(s,370,cy,b.detail,431,22,ink,true);
    if (b.modes) {
      list(b.modes,1,3,'单个位置最多并列三种模式');
      requireValue(new Set(b.modes.map(m=>m.type)).size===b.modes.length,'模式重复');
      mark(s,'branch-rule',184,y+55,614,1,rule);
      b.modes.forEach((mode,j)=>{
        const t=types.get(mode.type);
        requireValue(t,'模式缺少主干对应层型');
        const v=y+55+(h-55)*(j+.5)/b.modes.length;
        mark(s,'mode-'+j,184,v-8,16,16,t.fill);
        words(s,212,v,t.name,151,21,t.color==='reuse'?muted:t.fill,true);
        words(s,370,v,mode.detail,434,20.5);
      });
    }
    const port=(i+1)/(branches.length+1);
    s.edge('hidden',id);
    s.edge(id,'mix',{targetPort:[0,port],color:b.color==='reuse'?muted:tint});
    y+=h+16;
  }
  box(s,'projection',1158,563,143,90,a.output,tints.main,rule,{color:main});
  s.edge('mix','projection');
  if (a.note) words(s,51,847,a.note,1226,21,muted);
}

function feedForward(s,f) {
  heading(s,'ffn',1340,368,f.title,325);
  if (f.scope) words(s,1870,368,f.scope,195,21,muted,true,'end');
  if (f.kind==='dense') {
    requireText(f.label,'ffn.label');
    box(s,'dense',1372,552,430,112,f.label,tints.refresh,rule,{color:refresh});
    s.edge('projection','dense');
  } else {
    requireValue(f.kind==='moe','请明确指定前馈类型 dense 或 moe');
    const {experts,active,shared}=f;
    requireValue([experts,active,shared].every(Number.isInteger) && experts>=active && active>0 && shared>=0,'路由或共享专家数量无效');
    const y=shared?412:509;
    box(s,'routed',1383,y,361,198,'',tints.refresh,'#ADD2C9');
    words(s,1563,y+34,'路由专家 · '+experts+' 选 '+active,342,24,refresh,true,'middle');
    // 仅展示数量。亮格代表一次路由的激活数，不指向特定专家 ID。
    if (experts<=128) {
      const cols=Math.min(16,experts), rows=Math.ceil(experts/cols);
      const dx=283/cols, dy=81/rows;
      for (let k=0;k<experts;k++) {
        const offset=(k+Math.floor(k/cols)*3)%cols + Math.floor(k/cols)*cols;
        const j=experts%cols===0?offset:k;
        const lit=Math.floor((j+1)*active/experts)>Math.floor(j*active/experts);
        mark(s,'expert-'+k,1422+(k%cols)*dx,y+61+Math.floor(k/cols)*dy,dx-4,dy-3,lit?refresh:'#BBDDD3');
      }
    } else {
      mark(s,'expert-total',1422,y+92,283,18,'#BBDDD3');
      mark(s,'expert-active',1422,y+92,283*active/experts,18,refresh);
    }
    words(s,1563,y+167,'按 token 路由并加权汇总',350,20,ink,false,'middle');
    s.edge('projection','routed');
    if (shared) {
      box(s,'shared',1383,651,361,108,'共享专家 × '+shared,tints.refresh,'#ADD2C9',{color:refresh});
      box(s,'sum',1791,581,54,54,'+',white,refresh,{shape:'operator',color:refresh,fs:30});
      s.edge('projection','shared');
      s.edge('routed','sum',{targetPort:'n',color:refresh});
      s.edge('shared','sum',{targetPort:'s',color:refresh});
    }
  }
  if (f.note) words(s,1870,847,f.note,565,21,muted,false,'end');
}

function overview(model) {
  const s=new A.Scene(1920,1080,model.title);
  s.profile='model-insight';
  heading(s,'title',50,54,model.title,1175,45);
  words(s,1870,59,model.scope,625,24,muted,true,'end');
  for (const y of [96,326]) mark(s,'rule-'+y,50,y,1820,1,rule);
  const types=addLayerStrip(s,model);
  attention(s,model.attention,types);
  feedForward(s,model.ffn);
  const aux=model.auxiliary;
  if (aux) {
    list(aux.steps,2,5,'可选路径使用 2–5 个阶段');
    mark(s,'rule-aux',50,885,1820,1,rule);
    heading(s,'aux-head',50,948,aux.title,310);
    words(s,69,991,aux.subtitle,286,21,muted);
    const step=1516/aux.steps.length;
    aux.steps.forEach(([name,detail],i)=>{
      const id='aux-'+i,x=359+step*i;
      box(s,id,x,923,step-53,91,'',tints.extra,'#CDC1DA');
      words(s,x+(step-53)/2,951,name,step-71,23,extra,true,'middle');
      words(s,x+(step-53)/2,988,detail,step-71,20,ink,false,'middle');
      if(i) s.edge('aux-'+(i-1),id,{color:extra});
    });
  } else {
    // 没有辅助路径时让主流程占满可用高度。
    for (const item of [...s.nodes,...s.labels]) {
      if (item.y<394) continue;
      item.y=394+(item.y-394)*1.34;
      if (item.h) item.h*=1.34;
    }
  }
  return s;
}

module.exports={colors,addLayerStrip,overview};
if (require.main===module) {
  const fs=require('node:fs'),path=require('node:path');
  const [input,output,option,...rest]=process.argv.slice(2);
  if(!input||!output||rest.length||(option && option!=='--drawio')) {
    throw Error('node model_overview.cjs INPUT.json OUTPUT_DIR [--drawio]');
  }
  const scene=overview(JSON.parse(fs.readFileSync(input,'utf8').replace(/^\uFEFF/,'')));
  const report=A.audit(scene);
  if (!report.ok) throw Error(report.errors.join('\n'));
  fs.mkdirSync(output,{recursive:true});
  const files={
    'overview.svg':A.svg(scene),
    'overview.scene.json':JSON.stringify(A.sceneData(scene),null,2),
    'overview.audit.json':JSON.stringify(report,null,2)
  };
  if (option==='--drawio') files['overview.drawio']=A.drawio(scene);
  for (const [file,body] of Object.entries(files)){
    fs.writeFileSync(path.join(output,file),body+'\n','utf8');
  }
}
