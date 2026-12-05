#!/usr/bin/env python3
"""Three reproducible orthographic-projection lessons; not an image solver.

The examples use a normalized page coordinate system (y downward). New problems
must supply their own geometry. render_scene.py owns presentation and filtering.
"""
from __future__ import annotations

# BEGIN OFFLINE COURSE SOURCE
if __package__:
    from .release_support import source_path as _course_source_path
else:
    from release_support import source_path as _course_source_path
__file__ = _course_source_path(__file__)
# END OFFLINE COURSE SOURCE

import argparse
import json
import math
from pathlib import Path

import numpy as np

BLACK = '#17232D'
RED = '#CF4639'
BLUE = '#1683A6'
ORANGE = '#BB7924'
GRAY = '#87939E'
LIGHT = '#E0E6E9'
DASH = 'hidden'
CENTER = 'center'


class Scene:
    def __init__(self, title, xlim, ylim):
        self.x0, self.y0 = xlim[0], ylim[0]
        self.data = {'version': 1, 'title': title,
                     'width': xlim[1]-xlim[0], 'height': ylim[1]-ylim[0],
                     'elements': []}
        self.font_factor = self.data['width'] / (12*72)

    def xy(self, p):
        return [float(p[0])-self.x0, float(p[1])-self.y0]

    def add(self, **element):
        element['id'] = f"element-{len(self.data['elements'])+1:04d}"
        self.data['elements'].append(element)


def role(color, line_type='visible'):
    if color == RED:
        return 'solution'
    if color == BLUE:
        return 'construction'
    if color == ORANGE:
        return 'transfer'
    if line_type == 'center':
        return 'center'
    if color == LIGHT:
        return 'note'
    return 'given'


def line(ax, pts, color=BLACK, lw=2.0, ls='-', alpha=1, z=5):
    line_type = ls if ls in ('hidden', 'center') else 'visible'
    layer = role(color, line_type)
    stage = {'given': 0, 'center': 0, 'note': 0, 'transfer': 2,
             'construction': 2, 'solution': 4 if line_type == 'hidden' else 3}[layer]
    ax.add(type='polyline', points=[ax.xy(p) for p in pts], layer=layer,
           line_type=line_type, color=color, width=lw*ax.font_factor,
           opacity=float(alpha), stage=stage)


def aux(ax, pts, strong=False, alpha=None):
    line(ax, pts, BLUE, 1.25 if strong else .72,
         alpha=(.84 if strong else .32) if alpha is None else alpha)


def text(ax, x, y, label, size=12, color=BLACK, weight='normal',
         ha='left', va='center', rotation=0, z=20, bg=False, layer=None, stage=None):
    if layer is None:
        layer = {'solution': 'solution', 'construction': 'construction',
                 'transfer': 'transfer'}.get(role(color), 'note')
    if '（补全）' in label:
        label = label.replace('（补全）', '（作图区）')
        layer = 'note'
    if stage is None:
        stage = {'solution': 4, 'construction': 1, 'transfer': 2}.get(layer, 0)
    ax.add(type='text', at=ax.xy((x,y)), text=label, size=size*ax.font_factor,
           color=color, bold=weight=='bold',
           anchor={'left':'start','center':'middle','right':'end'}[ha],
           rotation=-rotation, layer=layer, stage=stage)


def dot(ax, p, color=BLUE, label=None, offset=(7,-8), size=3.6):
    ax.add(type='point', at=ax.xy(p), radius=size*.45*ax.font_factor,
           color=color, layer=role(color), stage=1)
    if label:
        text(ax, p[0]+offset[0], p[1]+offset[1], label, 11.5,
             color=color, weight='bold')


def arrow(ax, a, b, color=BLUE):
    line(ax,[a,b],color,1.3)
    dx,dy=b[0]-a[0],b[1]-a[1]
    length=math.hypot(dx,dy)
    if not length:
        return
    ux,uy=dx/length,dy/length
    line(ax,[(b[0]-6*ux+3*uy,b[1]-6*uy-3*ux),b,
             (b[0]-6*ux-3*uy,b[1]-6*uy+3*ux)],color,1.3)


def circle(ax, center, radius, color=BLACK, lw=2, start=0, end=360):
    t=np.linspace(math.radians(start),math.radians(end),250)
    line(ax,np.c_[center[0]+radius*np.cos(t),center[1]+radius*np.sin(t)],color,lw)


def page(title, subtitle, xlim, ylim, title_y, legend_y):
    ax=Scene(title,xlim,ylim)
    left=xlim[0]+22
    text(ax,left,title_y,title,22,weight='bold')
    text(ax,left,title_y+31,subtitle,11.8,color='#596773')
    for x,c,label in zip([left,left+178,left+376,left+562],
                          [BLACK,BLUE,ORANGE,RED],
                          ['题目已知','投影辅助线','45° 转向线','补全线（含虚线）']):
        line(ax,[(x,legend_y),(x+26,legend_y)],c,1.8)
        text(ax,x+34,legend_y,label,10.2,color=c)
    return ax,ax


def footer(ax, x0, x1, y, rows):
    line(ax,[(x0,y-22),(x1,y-22)],LIGHT,.8)
    for i,row in enumerate(rows):
        text(ax,x0,y+i*28,row,11.5,color='#364551',
             layer='solution' if i==2 else 'construction',stage=4 if i==2 else 2)


# Verified example geometry is defined below. Presentation helpers above convert
# all coordinates into the same explicit scene schema used for arbitrary lessons.


def q1():
    fig,ax=page('01  组合体：补左视图',
        '主视图取高度，俯视图取深度；左视图画在主视图右侧。',
        (150,970),(-55,755),-22,41)
    # Height alignment. Draw the guides first, behind all object edges.
    for y,x0,x1 in [(82,408,774),(105.5,408,774),(210.5,408,774),
                    (226,604,897),(272,545,897),(330,604,897)]:
        aux(ax,[(x0,y),(x1+11,y)])
    # Existing front/top correspondence.
    for x in [211,270,312,503,545,604]:
        aux(ax,[(x,330),(x,393)],alpha=.22)
    depth=[(393,604,82,'后缘'),(467,545,82,'耳板前缘'),
           (546,503,272,'槽后壁'),(590,604,226,'前缘')]
    for i,(v,x0,yt,label) in enumerate(depth):
        u=v+307
        aux(ax,[(x0,v),(u,v),(u,yt)])
        dot(ax,(u,v),label=chr(65+i),offset=(10,1),size=3)
    line(ax,[(682,375),(915,608)],ORANGE,1.2,z=2)
    text(ax,906,568,'45°',12,color=ORANGE,rotation=-45,bg=True)
    # Front: low central bed, tall side rails, rear lug.
    line(ax,[(211,330),(604,330),(604,226),(545,226)])
    line(ax,[(211,330),(211,226),(270,226)])
    line(ax,[(312,272),(312,330)])
    line(ax,[(503,272),(503,330)])
    C=np.array([408.,158.]); radius=76.
    def tangent(p, sign):
        v=np.array(p)-C; d2=v@v
        return C+radius**2/d2*v+sign*radius*math.sqrt(d2-radius**2)/d2*np.array([-v[1],v[0]])
    tl=tangent([270,226],+1); tr=tangent([545,226],-1)
    line(ax,[(270,272),(270,226),tl])
    line(ax,[tr,(545,226),(545,272),(270,272)])
    circle(ax,C,radius,start=math.degrees(math.atan2(tl[1]-158,tl[0]-408)),
           end=math.degrees(math.atan2(tr[1]-158,tr[0]-408)))
    circle(ax,(408,158),52.5)
    line(ax,[(408,67),(408,346)],GRAY,.8,CENTER,z=7)
    line(ax,[(284,158),(533,158)],GRAY,.8,CENTER,z=7)
    # Top view, including open front notch and the hidden bore generators.
    line(ax,[(211,393),(604,393),(604,590),(503,590),(503,546),
             (312,546),(312,590),(211,590),(211,393)])
    for x in [270,545]: line(ax,[(x,393),(x,590)])
    line(ax,[(270,467),(545,467)])
    for x in [355.5,460.5]: line(ax,[(x,393),(x,467)],GRAY,1.0,DASH)
    line(ax,[(408,374),(408,608)],GRAY,.8,CENTER,z=7)
    # Completed left view.
    line(ax,[(700,330),(897,330),(897,226),(774,226),(774,82),
             (700,82),(700,330)],RED,2.2,z=8)
    line(ax,[(700,226),(774,226)],RED,2.2,z=8)
    for p in [[(700,105.5),(774,105.5)],[(700,210.5),(774,210.5)],
              [(774,226),(774,272)],[(774,272),(897,272)],
              [(853,272),(853,330)]]:
        line(ax,p,RED,1.35,DASH,z=9)
    line(ax,[(689,158),(786,158)],GRAY,.8,CENTER,z=10)
    text(ax,211,61,'主视图（已知）',11.3,color='#596773')
    text(ax,211,377,'俯视图（已知）',11.3,color='#596773')
    text(ax,700,61,'左视图（补全）',11.3,color=RED,weight='bold')
    text(ax,700,354,'后',10.5,color='#596773')
    text(ax,891,354,'前',10.5,color='#596773')
    text(ax,650,634,'A 后缘   B 耳板前缘   C 槽后壁   D 前缘',10.2,color=BLUE)
    footer(ax,172,944,668,[
        '① 高平齐：从主视图的顶点、孔上下缘、台阶和底面向右投影。',
        '② 宽相等：俯视图向右，经 45° 转向后向上，确定左视图各深度位置。',
        '③ 圆孔的不可见轮廓，以及被侧翼遮住的低台面和凹槽棱边，用虚线表示。',
    ])
    return fig

def q2():
    fig,ax=page('02  相交立体：补正面投影',
        '俯视图定左右，侧视图定高低；用同一深度的点逐点求相贯线。',
        (180,970),(560,1320),590,653)
    R,r=120.,80.
    xc,yh,uw,ybase=434.,1038.,790.,861.
    # Envelope transfer.
    for x,y0 in [(236,741),(632,741),(354,692),(514,692)]:
        aux(ax,[(x,y0),(x,918 if x in (236,632) else (958 if x==354 else 1038))],alpha=.24)
    for y,x0,x1 in [(692,354,870),(741,236,790),(861,236,910)]:
        aux(ax,[(x0,y),(x1,y)],alpha=.24)
    line(ax,[(652,900),(928,1176)],ORANGE,1.2,z=2)
    text(ax,919,1128,'45°',12,color=ORANGE,rotation=-45,bg=True)
    samples=[]
    for d in [0.,40.,60.,80.]:
        x=xc+math.sqrt(r*r-d*d)
        v=yh+d
        u=uw+d
        y=ybase-math.sqrt(R*R-d*d)
        samples.append((d,x,y,u,v))
        aux(ax,[(x,v),(u,v),(u,y),(x,y),(x,v)],strong=d==60)
        dot(ax,(x,y),color=BLUE,size=3.1 if d!=60 else 4.5)
        if d==60:
            dot(ax,(x,v),label='P俯',offset=(8,17),size=4.5)
            dot(ax,(u,y),label='P侧',offset=(25,-20),size=4.5)
            dot(ax,(x,y),label='P正',offset=(-33,-23),size=4.5)
            dot(ax,(u,v),size=4.0)
            arrow(ax,(610,v),(662,v))
            arrow(ax,(u,1008),(u,959))
            arrow(ax,(730,y),(678,y))
            arrow(ax,(x,909),(x,858))
    # Known side view.
    yjoin=ybase-math.sqrt(R*R-r*r)
    line(ax,[(710,yjoin),(710,692),(870,692),(870,yjoin)])
    circle(ax,(uw,ybase),R,start=180,end=360)
    line(ax,[(670,861),(910,861)])
    line(ax,[(790,681),(790,886)],GRAY,.8,CENTER,z=7)
    # Known top view.
    line(ax,[(236,918),(632,918),(632,1158),(236,1158),(236,918)])
    line(ax,[(434,958),(354,958),(354,1118),(434,1118)])
    circle(ax,(434,1038),r,start=-90,end=90)
    line(ax,[(212,1038),(654,1038)],GRAY,.8,CENTER,z=7)
    line(ax,[(434,937),(434,1139)],GRAY,.8,CENTER,z=7)
    # Completed front view. The cylinder upper silhouette is occluded in the middle.
    line(ax,[(236,741),(236,861),(632,861),(632,741),(514,741),
             (514,692),(354,692),(354,741),(236,741)],RED,2.2,z=8)
    line(ax,[(354,741),(354,yjoin),(434,yjoin)],RED,2.2,z=8)
    x=np.linspace(434,514,220)
    y=ybase-np.sqrt(R*R-r*r+(x-434)**2)
    line(ax,np.c_[x,y],RED,2.2,z=8)
    line(ax,[(434,680),(434,790)],GRAY,.8,CENTER,z=9)
    # Restore the key construction point on top of the result.
    pp=next(p for p in samples if p[0]==60)
    dot(ax,(pp[1],pp[2]),size=4.5)
    text(ax,236,677,'正视图（补全）',11.3,color=RED,weight='bold')
    text(ax,710,677,'侧视图（已知）',11.3,color='#596773')
    text(ax,236,899,'俯视图（已知）',11.3,color='#596773')
    text(ax,668,1200,'蓝色箭头：P 点的完整投影路径',10.5,color=BLUE)
    footer(ax,202,944,1230,[
        '① 在俯视图的右半圆上取点 P；同深度水平线经 45° 转向到侧视圆弧。',
        '② 侧视交点向左引水平线，与 P 的竖投影相交，得到正视相贯点。',
        '③ 多取几点后光滑连接；左段为水平线，右段为曲线，不要用圆弧替代。',
    ])
    return fig,samples

def q3():
    fig,ax=page('03  切口四棱锥：补俯视图与左视图',
        '先用水平辅助截面找成对的点，再按高平齐、宽相等补侧视。',
        (180,970),(1335,2140),1365,1428)
    a,H,h,b,k=124.,224.,62.,137.,1.875
    cx,cy,zb,sc=374.,1856.,1690.,780.
    rh=a*(1-h/H)
    re=a*(1-b/H)
    q=(b-h)/k
    ya=rh-q
    xa=-a*(1-b/H)/(1+a*k/H)
    za=b-k*xa
    S=np.array([0.,0.,H]); A=np.array([xa,0.,za]); C=np.array([-rh,0.,h])
    E1=np.array([0.,re,b]); E2=np.array([0.,-re,b])
    B1=np.array([q,ya,h]); B2=np.array([q,-ya,h])
    D1=np.array([0.,rh,h]); D2=np.array([0.,-rh,h])
    O=np.array([0.,0.,0.])
    pts={'S':S,'A':A,'C':C,'E1':E1,'E2':E2,'B1':B1,'B2':B2,'D1':D1,'D2':D2}
    Vleft=np.array([-a,0,0]); Vright=np.array([a,0,0])
    Vback=np.array([0,a,0]); Vfront=np.array([0,-a,0])
    def V(p): return (cx+p[0],zb-p[2])
    def T(p): return (cx+p[0],cy-p[1])
    def W(p): return (sc-p[1],zb-p[2])
    # Height projections from front to left view.
    for p,xend in [(S,sc),(A,sc),(E1,sc+re),(B2,sc+rh),(Vright,sc+a)]:
        v=V(p)
        aux(ax,[v,(xend+10,v[1])])
    # Horizontal auxiliary cross-sections and their right-hand extent.
    for zval,rr in [(h,rh),(b,re)]:
        yy=zb-zval
        aux(ax,[(cx,yy),(cx+rr,yy),(cx+rr,cy)])
        aux(ax,[(cx-rr,cy),(cx,cy-rr),(cx+rr,cy),(cx,cy+rr),(cx-rr,cy)],alpha=.42)
    # Downward projections of known cutting points.
    for p,target in [(A,T(A)),(C,T(C)),(B1,T(B2))]:
        aux(ax,[V(p),target])
    aux(ax,[V(E1),T(E2)],alpha=.25)
    # 45-degree transfer from top into the left view.
    line(ax,[(638,1714),(922,1998)],ORANGE,1.2,z=2)
    text(ax,916,1951,'45°',12,color=ORANGE,rotation=-45,bg=True)
    for p in [Vback,D1,E1,B1,A,E2,B2,D2,Vfront]:
        t=T(p); w=W(p); turn=(w[0],t[1])
        aux(ax,[t,turn,w],alpha=.25)
        dot(ax,turn,size=2.5)
    # Known front projection, normalized from photograph proportions.
    line(ax,[V(S),V(A),V(B1),V(C),V(Vleft),V(Vright),V(S)])
    line(ax,[V(S),V(E1)])
    line(ax,[V(D1),V(O)])
    line(ax,[(cx,1690),(cx,1719)],GRAY,.75,CENTER,z=6)
    # Known top perimeter and center lines.
    line(ax,[T(Vleft),T(Vback),T(Vright),T(Vfront),T(Vleft)])
    line(ax,[(226,cy),(526,cy)],GRAY,.8,CENTER,z=6)
    line(ax,[(cx,1717),(cx,1996)],GRAY,.8,CENTER,z=6)
    # Top cutting outlines. The common cutting edge is hidden below the upper body.
    for chain in [[C,D1,B1],[C,D2,B2],[A,E1,B1],[A,E2,B2]]:
        line(ax,[T(p) for p in chain],RED,2.0,z=8)
    line(ax,[T(B1),T(B2)],RED,1.3,DASH,z=8)
    # Surviving original ridges in the incomplete top view.
    for chain in [[O,Vright],[O,A],[C,Vleft],[O,E1],[D1,Vback],
                  [O,E2],[D2,Vfront]]:
        line(ax,[T(p) for p in chain],RED,2.0,z=9)
    # Completed left-view outline with the narrow upper neck.
    side=[S,E2,B2,D2,Vfront,Vback,D1,B1,E1,S]
    line(ax,[W(p) for p in side],RED,2.2,z=8)
    line(ax,[W(E1),W(A),W(E2)],RED,2.0,z=8)
    line(ax,[W(D1),W(D2)],RED,2.0,z=9)
    line(ax,[W(S),W(A)],RED,2.0,z=9)
    line(ax,[W(A),W(np.array([0.,0.,h]))],RED,1.3,DASH,z=8)
    line(ax,[(sc,zb-h),(sc,zb)],RED,2.0,z=9)
    # Point labels, kept to the key loci used in the construction.
    for name,p,off in [('A',A,(-20,-3)),('E',E1,(9,-7)),('B',B1,(10,-4)),('C',C,(-20,-5))]:
        dot(ax,V(p),label=name,offset=off,size=3.2)
    for name,p,off in [('A',A,(-22,14)),('C',C,(-8,-18)),
                       ('E1',E1,(-30,13)),('E2',E2,(-30,-10)),
                       ('B1',B1,(8,-12)),('B2',B2,(8,15))]:
        dot(ax,T(p),label=name,offset=off,size=3.0)
    for name,p,off in [('A',A,(10,-7)),('E1',E1,(-35,-7)),
                       ('E2',E2,(9,-7)),('B1',B1,(-20,-18)),('B2',B2,(10,-9))]:
        dot(ax,W(p),label=name,offset=off,size=3.0)
    text(ax,250,1449,'主视图（已知）',11.0,color='#596773')
    text(ax,696,1449,'左视图（补全）',11.0,color=RED,weight='bold')
    text(ax,236,1713,'俯视图（补全）',11.0,color=RED,weight='bold')
    text(ax,621,2022,'蓝色小菱形：水平辅助截面',10.8,color=BLUE)
    footer(ax,202,944,2053,[
        '① 主视图标出 A、E、B、C；E 和 B 在俯视中各对应前、后两个点。',
        '② 用两个水平辅助截面定位 E1/E2、B1/B2，再经 45° 转向补左视图。',
        '③ 俯视的 B1B2 及左视中央被遮挡的一段画虚线。示例按统一比例绘制。',
    ])
    # Geometric validation: all cutting vertices lie on the original pyramid.
    residuals=[]
    for name,p in pts.items():
        if name=='S': continue
        residuals.append(abs(abs(p[0])+abs(p[1])-a*(1-p[2]/H)))
    assert max(residuals)<1e-8
    for p in [A,E1,E2,B1,B2]: assert abs(p[2]+k*p[0]-b)<1e-8
    for p in [B1,B2,C,D1,D2]: assert abs(p[2]-h)<1e-8
    # Hidden common edge in the top view: the roof remains above it.
    assert H*(1-abs(q)/a)>h
    return fig, {key:value.tolist() for key,value in pts.items()}


def build_scene(case):
    """Return one of three known-valid scene dictionaries."""
    case=str(case)
    if case=='1':
        obj=q1()
    elif case=='2':
        obj=q2()[0]
    elif case=='3':
        obj=q3()[0]
    else:
        raise ValueError('case must be 1, 2, or 3')
    return obj.data


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--case',choices=('1','2','3','all'),default='all')
    parser.add_argument('--mode',choices=('full','construction','answer','exercise'),default='full')
    parser.add_argument('--out',required=True,type=Path,help='Output directory for this task')
    parser.add_argument('--formats',default='svg,png,pdf')
    parser.add_argument('--stage',type=int,default=None)
    args=parser.parse_args()
    from render_scene import render
    args.out.mkdir(parents=True,exist_ok=True)
    cases=['1','2','3'] if args.case=='all' else [args.case]
    outputs=[]
    for case in cases:
        scene=build_scene(case)
        outputs.extend(str(p) for p in render(scene,args.out/f'lesson-{case}-{args.mode}',
                       mode=args.mode,formats=tuple(args.formats.split(',')),stage=args.stage))
    print(json.dumps({'outputs':outputs},ensure_ascii=False))


if __name__=='__main__':
    main()
