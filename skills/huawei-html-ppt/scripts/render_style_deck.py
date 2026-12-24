"""Render two-style JSON decks, and local diagram assets (stdlib only)."""
from pathlib import Path
from chart_svg import chart_svg
from diagram_export import drawio, export_diagram, prepare_diagram, svg
import argparse, base64, html, json
import render_project_report as project
from source_images import image_html
from figure_colors import materialize
import model_insight
import paper_report

ROOT=Path(__file__).resolve().parents[1]
E=lambda v: html.escape(str(v),quote=True)


def render(spec,outdir,asset_root=ROOT):
    outdir=Path(outdir);outdir.mkdir(parents=True,exist_ok=True);(outdir/'diagrams').mkdir(exist_ok=True)
    catalog=json.loads((asset_root/'assets/two-style/layouts.json').read_text(encoding='utf-8'))
    style=spec['style'];assert style in catalog['styles']
    spec=materialize(spec)
    model_pages=(style=='insight-analysis' and spec.get('report_kind')!=paper_report.KIND
                 and spec.get('generation',{}).get('page_profile')==model_insight.PROFILE)
    styles=(asset_root/'assets/two-style/style.css').read_text(encoding='utf-8')+'\n'+(asset_root/'assets/project-report/style.css').read_text(encoding='utf-8')+'\n'+(asset_root/'assets/slide-viewer.css').read_text(encoding='utf-8')
    if any(s.get('layout') in paper_report.LAYOUTS for s in spec['slides']):
        styles+='\n'+(asset_root/'assets/paper-report.css').read_text(encoding='utf-8')
    viewer=(asset_root/'assets/slide-viewer.js').read_text(encoding='utf-8')
    if style=='technical-project' or model_pages:
        styles+='\n'+(asset_root/'assets/source-figures.css').read_text(encoding='utf-8')
        viewer+='\n'+(asset_root/'assets/source-figures.js').read_text(encoding='utf-8')
    logo=base64.b64encode((asset_root/'assets/huawei-logo.png').read_bytes()).decode()
    pages=[]
    with_drawio = spec.get('export_drawio') is True
    for n,s in enumerate(spec['slides'],1):
        lay=catalog['layouts'][s['layout']];assert lay['style']==style,(style,s['layout'])
        if s['layout'] in paper_report.LAYOUTS:
            pages.append(paper_report.render_frontmatter(s,spec,n,logo))
            continue
        if lay.get('class')=='project-report':
            ds=[]
            if s['layout']=='project-portfolio': body=project.portfolio(s,ds)
            elif s['layout']=='project-landscape': body=project.landscape(s)
            elif s['layout']=='project-coordination': body=project.coordination(s)
            else: body=project.explainer(s)
            for k,d in enumerate(ds,1):
                export_diagram(d, outdir/'diagrams', f'{n:02d}-{k}', drawio_enabled=with_drawio)
            pages.append(f'<article class="slide project-report" data-slide="{n}" data-layout="{s["layout"]}"><span class="context">{E(s.get("context",""))}</span><h1>{E(s["title"])}</h1>{body}<footer><span>{n:02d} / {len(spec["slides"]):02d}</span><img alt="HUAWEI" src="data:image/png;base64,{logo}"></footer></article>')
            continue
        feature_conclusion=style=='technical-project' and s.get('header_mode')=='conclusion'
        if feature_conclusion:
            lines=s.get('conclusion')
            lines=lines if isinstance(lines,list) else [lines]
            assert lines and all(isinstance(v,str) and v.strip() for v in lines)
            top='<aside class="feature-conclusion" aria-label="分析结论"><strong>分析结论</strong><div>'+''.join(f'<p>{E(v).replace(chr(10),"<br>")}</p>' for v in lines)+'</div></aside>'
        elif style=='technical-project':
            labels=s.get('labels',lay['header']);assert labels in [['挑战','目标'],['目标','进展']]
            assert len(s.get('summary',[]))==2
            top='<div class="summary">'+''.join(f'<div class="pair"><strong>{E(l)}</strong><p>{E(v)}</p></div>' for l,v in zip(labels,s['summary']))+'</div>'
        else:
            assert s.get('conclusion')
            top=f'<aside class="insight-conclusion" aria-label="分析结论"><strong class="conclusion-label">分析结论</strong><p>{E(s["conclusion"])}</p></aside>'
        panels=[]
        for k,p in enumerate(s['panels'],1):
            body=''
            for block_index,b in enumerate(p['blocks'],1):
                if b['type']=='diagram':
                    d=prepare_diagram(b['data']);stem=f'{n:02d}-{k}'
                    if sum(v['type']=='diagram' for v in p['blocks'])>1:stem+=f'-{block_index}'
                    body+=export_diagram(d, outdir/'diagrams', stem, drawio_enabled=with_drawio)
                elif b['type']=='image':body+=image_html(b)
                elif b['type']=='chart':body+=chart_svg(b['data'],insight=style=='insight-analysis')
                elif b['type']=='text':body+=f'<p class="{E(b.get("class",""))}">{E(b["text"]).replace(chr(10),"<br>")}</p>'
                elif b['type']=='heading':body+=f'<h3>{E(b["text"])}</h3>'
                elif b['type']=='bullets':body+='<ul>'+''.join(f'<li>{E(v)}</li>' for v in b['items'])+'</ul>'
                elif b['type']=='table':
                    widths=b.get('widths',[1/len(b['headers'])]*len(b['headers']))
                    body+='<div class="table-wrap"><table><colgroup>'+''.join(f'<col style="width:{w*100}%">' for w in widths)+'</colgroup><thead><tr>'+''.join(f'<th>{E(v)}</th>' for v in b['headers'])+'</tr></thead><tbody>'
                    for row in b['rows']:body+='<tr>'+''.join(f'<td>{E(v).replace(chr(10),"<br>")}</td>' for v in row)+'</tr>'
                    body+='</tbody></table></div>'
            image_class=' image-panel' if any(b['type']=='image' for b in p['blocks']) else ''
            panels.append(f'<section class="frame {E(p.get("class",""))}{image_class}"><h2>{E(p["title"])}</h2>{body}</section>')
        widths=s.get('panel_widths')
        grid_style=(' style="grid-template-columns:'+ ' '.join(f'{float(w):g}fr' for w in widths)+'"') if widths else ''
        page_class=' feature-analysis-page' if feature_conclusion else ''
        if model_pages: page_class=' model-insight'
        pages.append(f'<article class="slide {style}{page_class}" data-slide="{n}" data-layout="{s["layout"]}"><span class="eyebrow">{E(spec.get("chapter",catalog["styles"][style]["name"]))}</span><h1>{E(s["title"])}</h1><div class="head-rule"></div>{top}<div class="body-grid {lay["class"]}"{grid_style}>{"".join(panels)}</div><footer><span>{n:02d} / {len(spec["slides"]):02d}　 Huawei Confidential</span><img alt="HUAWEI" src="data:image/png;base64,{logo}"></footer></article>')
    metadata=json.dumps(spec,ensure_ascii=False).replace('</','<\\/')
    doc=f'<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{E(spec["title"])}</title><style>{styles}</style></head><body><main class="deck">{"".join(pages)}</main><script type="application/json" id="deck-model">{metadata}</script><script>{viewer}</script></body></html>'
    output=outdir/(spec['title']+'.html');output.write_text(doc,encoding='utf-8');(outdir/'deck-model.json').write_text(json.dumps(spec,ensure_ascii=False,indent=2),encoding='utf-8')
    return str(output)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('spec');p.add_argument('outdir');p.add_argument('--assets-root',type=Path,default=ROOT);a=p.parse_args()
    print(render(json.loads(Path(a.spec).read_text(encoding='utf-8')),a.outdir,a.assets_root))
