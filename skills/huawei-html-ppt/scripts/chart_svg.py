"""Render report charts from the supplied data, without a browser."""
import html
from figure_colors import series_colors

E = lambda value: html.escape(str(value), quote=True)


# Alternate marker silhouettes keep series legible in grayscale.
def _chart_marker(x, y, color, index):
    if index == 1:
        return f'<rect x="{x-4}" y="{y-4}" width="8" height="8" fill="{color}"/>'
    if index == 2:
        return f'<path d="M{x} {y-5.5}l5.5 5.5 -5.5 5.5 -5.5 -5.5Z" fill="{color}"/>'
    return f'<circle cx="{x}" cy="{y}" r="{4.4 if index is not None else 3.5}" fill="{color}"/>'


def chart_svg(data, *, insight=True):
    """Simple report charts; shared data only, no estimated or generated values."""
    width,height=660,370;left,top,right,bottom=72,48,24,62
    w,h=width-left-right,height-top-bottom
    labels=data['x'];series=data['series'];maximum=max(v for s in series for v in s['values']) or 1
    maximum*=1.12
    colors = series_colors(series) if insight else ['#C00000','#666666','#1D1D1A']
    bar_fills = colors if insight else ['#C00000','#BDBDBD','#E7E7E7']
    out=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" aria-label="{E(data.get("title","数据图"))}">']
    for i in range(5):
        y=top+h-h*i/4;value=maximum*i/4
        out.append(f'<line x1="{left}" y1="{y}" x2="{width-right}" y2="{y}" stroke="#D9D9D9"/><text x="{left-8}" y="{y+5}" text-anchor="end" font-size="14" fill="#666666">{value:.3g}</text>')
    numeric_x=data['kind']=='line' and len(labels)>1 and all(isinstance(v,(int,float)) for v in labels)
    def px(i):
        if numeric_x:return left+w*(labels[i]-min(labels))/(max(labels)-min(labels))
        return left+w*(i+.5)/len(labels)
    for i,label in enumerate(labels):
        out.append(f'<text x="{px(i)}" y="{top+h+25}" text-anchor="middle" font-size="14" fill="#1D1D1A">{E(label)}</text>')
    for j,s in enumerate(series):
        color=E(s['color']) if 'color' in s else colors[j]
        fill=color if 'color' in s else bar_fills[j]
        points=[]
        for i,value in enumerate(s['values']):
            x,y=px(i),top+h-value/maximum*h;points.append(f'{x},{y}')
            if data['kind']=='bar':
                bw=w/len(labels)*.72/len(series);x+=bw*(j-len(series)/2)
                out.append(f'<rect x="{x}" y="{y}" width="{bw-3}" height="{top+h-y}" fill="{fill}" stroke="{color}" stroke-width="1"/>')
            else:
                out.append(_chart_marker(x,y,color,j if insight else None))
        if data['kind']=='line':out.append(f'<polyline points="{" ".join(points)}" fill="none" stroke="{color}" stroke-width="2.5"'+(' stroke-dasharray="6 3"' if j==2 else '')+'/>')
        if insight and data['kind']=='line':
            out.append(_chart_marker(left+j*170+8,17,color,j))
        out.append(f'<rect x="{left+j*170}" y="15" width="16" height="4" fill="{color}"/><text x="{left+22+j*170}" y="24" font-size="14" fill="#1D1D1A">{E(s["name"])}</text>')
    out.append(f'<text x="{left}" y="{height-5}" font-size="14" fill="#666666">{E(data.get("x_label",""))}</text><text x="8" y="{top-7}" font-size="14" fill="#666666">{E(data.get("y_label",""))}</text></svg>')
    return ''.join(out)
