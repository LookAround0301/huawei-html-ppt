"""Local export for width/height/elements diagrams. SVG and JSON are the source pair."""
import copy
import hashlib
import html
import json
from xml.etree.ElementTree import Element, SubElement, tostring

E = lambda value: html.escape(str(value), quote=True)


def export_diagram(diagram, directory, stem, *, drawio_enabled=False):
    """Use the same SVG for the standalone file and embedded panel."""
    markup = svg(diagram, 'arrow-' + stem)
    (directory / (stem + '.svg')).write_text(markup, encoding='utf-8')
    (directory / (stem + '.json')).write_text(
        json.dumps(diagram, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    if drawio_enabled:
        drawio(diagram, directory / (stem + '.drawio'))
    return markup


def prepare_diagram(diagram):
    """Use the accepted black/gray/red label policy without altering topology."""
    result=copy.deepcopy(diagram)
    if result.get('preserve_text_colors',False):
        return result
    gray={'#666666','#5C6974','#73828D','#929292','#667580'}
    red={'#C00000','#E9002F','#C20041','RED'}
    for element in result.get('elements',[]):
        if element.get('type')!='text':
            continue
        color=element.get('color','#1D1D1A').upper()
        element['color']=('#C00000' if color in red else '#666666' if color in gray
                          else '#FFFFFF' if color in {'#FFFFFF','WHITE'} else '#1D1D1A')
    return result

def svg(d, marker_prefix=None):
    marker_prefix=marker_prefix or 'arrow-'+hashlib.sha256(json.dumps(d,sort_keys=True).encode()).hexdigest()[:12]
    colors=sorted({e.get('stroke','#526573') for e in d['elements'] if e.get('arrow')})
    markers={c:f'{marker_prefix}-{n}' for n,c in enumerate(colors)}
    defs=''.join(f'<marker id="{E(key)}" markerWidth="9" markerHeight="9" refX="8" refY="4.5" orient="auto-start-reverse" markerUnits="userSpaceOnUse"><path d="M0,0 L9,4.5 L0,9 Z" fill="{E(color)}"/></marker>' for color,key in markers.items())
    out=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {d["width"]} {d["height"]}" role="img" aria-label="{E(d.get("title","技术图"))}"><defs>{defs}</defs>']
    for e in d['elements']:
        typ=e['type'];fill=e.get('fill','none');stroke=e.get('stroke','#526573');sw=e.get('sw',1.2)
        attrs=f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}"'+(' stroke-dasharray="6 4"' if e.get('dash') else '')
        if typ=='rect': out.append(f'<rect x="{e["x"]}" y="{e["y"]}" width="{e["w"]}" height="{e["h"]}" rx="{e.get("r",0)}" {attrs}/>')
        elif typ=='ellipse': out.append(f'<ellipse cx="{e["x"]+e["w"]/2}" cy="{e["y"]+e["h"]/2}" rx="{e["w"]/2}" ry="{e["h"]/2}" {attrs}/>')
        elif typ in ('line','polygon'):
            tag='polygon' if typ=='polygon' else 'polyline'
            points=' '.join(f'{p[0]},{p[1]}' for p in e['points'])
            out.append(f'<{tag} points="{points}" {attrs}'+(f' marker-end="url(#{markers[stroke]})"' if e.get('arrow') else '')+'/>')
        elif typ=='text':
            fs=e.get('fs',18);lines=e['text'].split('\n');anchor=e.get('anchor','start');x=e['x'];y=e['y']
            out.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{fs}" style="fill:{e.get("color","#202B35")};font-weight:{700 if e.get("bold") else 400}">')
            for i,line in enumerate(lines):out.append(f'<tspan x="{x}" dy="{0 if i==0 else fs*1.35}">{E(line)}</tspan>')
            out.append('</text>')
    return ''.join(out)+'</svg>'

def drawio(d,path):
    root=Element('mxfile',host='local');di=SubElement(root,'diagram',name=d.get('title','Diagram'),id='local-diagram')
    model=SubElement(di,'mxGraphModel',page='1',pageWidth=str(d['width']),pageHeight=str(d['height']));rt=SubElement(model,'root')
    SubElement(rt,'mxCell',id='0');SubElement(rt,'mxCell',id='1',parent='0')
    for i,e in enumerate(d['elements'],2):
        typ=e['type'];stroke=e.get('stroke','#526573');fill=e.get('fill','none');sw=e.get('sw',1.2)
        style=f'strokeColor={stroke};fillColor={fill};strokeWidth={sw};'+('dashed=1;' if e.get('dash') else '')
        a={'id':str(i),'parent':'1'}
        if typ=='line':
            a.update(edge='1',style=style+'edgeStyle=none;endArrow='+('block;' if e.get('arrow') else 'none;'))
            c=SubElement(rt,'mxCell',a);g=SubElement(c,'mxGeometry',relative='1',attrib={'as':'geometry'});ps=e['points']
            for p,role in [(ps[0],'sourcePoint'),(ps[-1],'targetPoint')]:SubElement(g,'mxPoint',x=str(p[0]),y=str(p[1]),attrib={'as':role})
            if len(ps)>2:
                ar=SubElement(g,'Array',attrib={'as':'points'})
                for p in ps[1:-1]:SubElement(ar,'mxPoint',x=str(p[0]),y=str(p[1]))
            continue
        if typ=='polygon':
            # All polygons in this library are triangular operation/projection shapes.
            xs=[p[0] for p in e['points']];ys=[p[1] for p in e['points']]
            x,y,w,h=min(xs),min(ys),max(xs)-min(xs),max(ys)-min(ys)
            style+='shape=triangle;direction=east;'
        else:
            x,y=e['x'],e['y'];w=e.get('w',220);h=e.get('h',len(e.get('text','').split('\n'))*e.get('fs',18)*1.35)
            if typ=='ellipse':style+='ellipse;'
            elif typ=='text':
                fs=e.get('fs',18);w=e.get('w',min(d['width'],max(len(v) for v in e['text'].split('\n'))*fs));h=len(e['text'].split('\n'))*fs*1.35
                if e.get('anchor')=='middle':x-=w/2
                y-=fs;style=f'text;html=0;whiteSpace=wrap;align={"center" if e.get("anchor")=="middle" else "left"};fontFamily=Microsoft YaHei;fontSize={fs};fontColor={e.get("color","#202B35")};fontStyle={1 if e.get("bold") else 0};'
                a['value']=e['text']
            else:style+='rounded='+('1;' if e.get('r') else '0;')
        a.update(vertex='1',style=style);c=SubElement(rt,'mxCell',a);SubElement(c,'mxGeometry',x=str(x),y=str(y),width=str(w),height=str(h),attrib={'as':'geometry'})
    path.write_text(tostring(root,encoding='unicode'),encoding='utf-8')
