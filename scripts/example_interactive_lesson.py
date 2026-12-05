#!/usr/bin/env python3
"""第 26 题的分步投影课件：四幅视图均由同一精确实体生成。

原图没有尺寸，本例沿用 example_ear_model 的一致比例模型。三正投影
共用 1.7 的比例；轴测图只做独立的等比适配，不改变实体或观察方向。

用法：
    python example_interactive_lesson.py --out /absolute/lesson.html
    python example_interactive_lesson.py --json /absolute/lesson.json

默认一次生成内嵌三维与 STEP 的 HTML，并保存同源 STEP 和回读报告。
HTML 写出交给 interactive_lesson.write_lesson。本文件仅组织已经确定的
几何、图层和教学步骤，不从图片推测实体，也不添加未经投影的答案边。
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


BLACK = "#000000"
BLUE = "#167fa4"
ORANGE = "#bd771c"
SCALE = 1.7
FRONT_ORIGIN = (350.0, 450.0)
TOP_ORIGIN = (350.0, 650.0)
LEFT_ORIGIN = (900.0, 450.0)
ISO_BOX = (1220.0, 595.0, 450.0, 450.0)
_TOL = 1e-5


def _union_intervals(intervals):
    result = []
    for low, high in sorted(intervals):
        if result and low <= result[-1][1] + _TOL:
            result[-1] = (result[-1][0], max(result[-1][1], high))
        else:
            result.append((low, high))
    return result


def _subtract_intervals(intervals, covered):
    """Remove only actual collinear interval coverage, never nearby edges."""
    result = []
    for low, high in intervals:
        cursor = low
        for start, end in covered:
            if end <= cursor + _TOL:
                continue
            if start >= high - _TOL:
                break
            if start > cursor + _TOL:
                result.append((cursor, min(start, high)))
            cursor = max(cursor, end)
            if cursor >= high - _TOL:
                break
        if cursor < high - _TOL:
            result.append((cursor, high))
    return result


def _curve_kind(path, p):
    """Identify the two exact cylinder-intersection projections by geometry."""
    depths, heights = zip(*path)
    c, q = p.ear_depth / 2, p.vertical_radius
    if (min(depths) < c-q-_TOL or max(depths) > c+q+_TOL
            or max(depths)-min(depths) <= _TOL
            or max(heights)-min(heights) <= _TOL):
        return None
    for name, radius in (("outer", p.ear_radius), ("inner", p.transverse_radius)):
        if all(abs(z - (p.centre_z + math.sqrt(radius*radius-q*q+(d-c)**2))) <= _TOL
               for d, z in path):
            return name
    return None


def _clean_left_projection(projection, p):
    """Remove only proven coincident left-view HLR fragments.

    OCP can emit both halves of a front/back cylinder intersection, plus a
    complete silhouette of that same projected curve. Points must agree
    with the same analytic cylinder-intersection locus to 1e-5 model units;
    a path is removed only if its entire depth interval is already covered.
    Visible coverage is considered before hidden coverage. Surviving curved
    paths are the original HLR samples, never newly drawn analytic curves.

    Straight paths are grouped only when they lie on the same horizontal or
    vertical line. Their intervals are united, then visible intervals are
    subtracted from hidden intervals. In particular, d=T,z=70..170 is covered
    by the visible ear edge z=85..200 and hidden base edge z=40..85; the latter
    is retained. The rear visible edge is then split at the high base level.
    """
    result = {"visible": [], "hidden": []}
    curves = {name: {kind: [] for kind in result} for name in ("outer", "inner")}
    lines = []
    for kind in ("visible", "hidden"):
        for path in projection[kind]:
            curve = _curve_kind(path, p)
            if curve:
                curves[curve][kind].append(path)
                continue
            depths, heights = zip(*path)
            if max(depths)-min(depths) <= _TOL:
                axis, fixed, interval = "vertical", depths[0], (min(heights), max(heights))
            elif max(heights)-min(heights) <= _TOL:
                axis, fixed, interval = "horizontal", heights[0], (min(depths), max(depths))
            else:
                # Preserve an unrecognised curve rather than guessing visibility.
                result[kind].append(path)
                continue
            group = next((g for g in lines if g["axis"] == axis and abs(g["fixed"]-fixed) <= _TOL), None)
            if group is None:
                group = {"axis": axis, "fixed": fixed, "visible": [], "hidden": []}
                lines.append(group)
            group[kind].append(interval)

    for group in curves.values():
        covered = []
        for kind in ("visible", "hidden"):
            for path in sorted(group[kind], key=lambda points: max(d for d, _ in points)-min(d for d, _ in points), reverse=True):
                interval = (min(d for d, _ in path), max(d for d, _ in path))
                if not _subtract_intervals([interval], _union_intervals(covered)):
                    continue
                result[kind].append(path)
                covered.append(interval)

    for group in lines:
        visible = _union_intervals(group["visible"])
        hidden = _subtract_intervals(_union_intervals(group["hidden"]), visible)
        fixed = group["fixed"]
        for kind, intervals in (("hidden", hidden), ("visible", visible)):
            for low, high in intervals:
                if group["axis"] == "vertical":
                    # The base-drawing portion needs a complete rear edge.
                    cuts = [low, high]
                    if kind == "visible" and low < p.h2-_TOL and high > p.h2+_TOL:
                        cuts.insert(1, p.h2)
                    for a, b in zip(cuts, cuts[1:]):
                        result[kind].append([(fixed, a), (fixed, b)])
                else:
                    result[kind].append([(low, fixed), (high, fixed)])
    return result


def _line(identifier, points, layer, view, stage, *, color=BLACK,
          width=2.4, line_type="visible", opacity=1.0):
    return dict(id=identifier, type="polyline", points=[list(point) for point in points],
                layer=layer, view=view, stage=stage, color=color, width=width,
                line_type=line_type, opacity=opacity)


def _text(identifier, at, text, layer, view, stage, *, color=BLACK,
          size=22, anchor="start", bold=False, rotation=0):
    return dict(id=identifier, type="text", at=list(at), text=text,
                layer=layer, view=view, stage=stage, color=color,
                size=size, anchor=anchor, bold=bold, rotation=rotation, opacity=1.0)


def _point(identifier, at, view, stage):
    return dict(id=identifier, type="point", at=list(at), layer="construction",
                view=view, stage=stage, color=BLUE, radius=3.2, opacity=1.0)


def build_example():
    """Return (lesson, exact_shape), keeping projection and export on one BRep."""
    try:
        from .cad_projection import project_shape
        from .example_ear_model import EarParameters, build_model, centerlines
    except ImportError:
        from cad_projection import project_shape
        from example_ear_model import EarParameters, build_model, centerlines

    p = EarParameters()
    shape = build_model(p)
    projections = {view: project_shape(shape, view, deflection=0.04)
                   for view in ("front", "top", "left", "iso")}
    projections["left"] = _clean_left_projection(projections["left"], p)
    r, a, b, t = p.base_radius, p.ear_radius, p.step_edge, p.ear_depth
    c, q = t/2, p.vertical_radius
    dm, dn = math.sqrt(r*r-b*b), math.sqrt(r*r-a*a)
    crown = p.centre_z+a

    def front(x, z):
        return [FRONT_ORIGIN[0]+SCALE*x, FRONT_ORIGIN[1]-SCALE*z]

    def top(x, d):
        return [TOP_ORIGIN[0]+SCALE*x, TOP_ORIGIN[1]+SCALE*d]

    def left(d, z):
        return [LEFT_ORIGIN[0]+SCALE*d, LEFT_ORIGIN[1]-SCALE*z]

    iso_points = [point for path in projections["iso"]["visible"] for point in path]
    xs, ys = zip(*iso_points)
    ix, iy, iw, ih = ISO_BOX
    iso_scale = min((iw-36)/(max(xs)-min(xs)), (ih-36)/(max(ys)-min(ys)))
    iso_x = ix+iw/2-iso_scale*(min(xs)+max(xs))/2
    iso_y = iy+ih/2+iso_scale*(min(ys)+max(ys))/2
    maps = {
        "front": lambda pt: front(*pt),
        "top": lambda pt: top(pt[0], -pt[1]),
        "left": lambda pt: left(*pt),
        "iso": lambda pt: [iso_x+iso_scale*pt[0], iso_y-iso_scale*pt[1]],
    }
    elements, actions, available = {}, [], set()

    def add(element):
        if element["id"] in elements:
            raise RuntimeError("Duplicate teaching element: "+element["id"])
        elements[element["id"]] = element
        if element["stage"] == 0:
            available.add(element["id"])
        return element["id"]

    # Only the actual known front/top views and the shared-BRep ISO are fixed.
    for view in ("front", "top", "iso"):
        layer = "solution" if view == "iso" else "given"
        for kind in ("hidden", "visible"):
            if view == "iso" and kind == "hidden":
                continue
            for index, line in enumerate(projections[view][kind]):
                add(_line(f"{view}-{kind}-{index}", [maps[view](pt) for pt in line],
                          layer, view, 0, line_type=kind, width=1.4 if kind == "hidden" else 2.5))
    axes = centerlines(p)
    for view in ("front", "top"):
        for index, line in enumerate(axes[view]):
            add(_line(f"{view}-axis-{index}", [maps[view](pt) for pt in line],
                      "given", view, 0, line_type="center", width=.85, opacity=.85))
    for view, xy, label in (("front", (80, 66), "主视图 · 已知"),
                            ("top", (80, 603), "俯视图 · 已知"),
                            ("iso", (1240, 565), "轴测结构")):
        add(_text("label-"+view, xy, label, "solution" if view == "iso" else "given",
                  view, 0, bold=True))
    add(_text("label-left", (900, 66), "左视图", "note", "left", 0, bold=True))

    def record(identifier, stage, kind, targets, sources, title, description,
               disclosure="construction", duration=0, hold=600):
        sources = [identifier for source in sources
                   for identifier in ([source] if isinstance(source, str) else source)]
        sources = list(dict.fromkeys(sources))
        if not sources or not set(sources) <= available:
            raise RuntimeError("A teaching action references an unlocated source: "+identifier)
        if any(elements[source]["stage"] != 0 and elements[source]["type"] != "point" for source in sources):
            raise RuntimeError("Only existing points or original known geometry may be highlighted: "+identifier)
        if actions and stage < actions[-1]["stage"]:
            raise RuntimeError("Teaching stages must follow drawing order: "+identifier)
        if any(elements[target]["stage"] != stage for target in targets):
            raise RuntimeError("Action and target stages disagree: "+identifier)
        actions.append(dict(id=identifier, stage=stage, kind=kind, targets=list(targets),
                            sources=sources, title=title, description=description,
                            duration_ms=duration, hold_ms=hold, disclosure=disclosure))
        available.update(targets)

    def observe(identifier, stage, sources, title, description, disclosure="construction"):
        record(identifier, stage, "observe", [], sources, title, description, disclosure, hold=700)

    def mark(identifier, stage, additions, sources, title, description, disclosure="construction"):
        targets = [add(element) for element in additions]
        record(identifier, stage, "mark", targets, sources, title, description, disclosure, hold=550)
        return targets

    def draw(identifier, element, sources, title, description, disclosure="construction"):
        target = add(element)
        length = sum(math.dist(x, y) for x, y in zip(element["points"], element["points"][1:]))
        duration = max(1000, min(4000, round(900+3*length)))
        record(identifier, element["stage"], "draw", [target], sources, title, description,
               disclosure, duration=duration, hold=650)
        return target

    def dot(identifier, at, view, stage, radius=2.6):
        result = _point(identifier, at, view, stage)
        result["radius"] = radius
        return result

    def known_at(view, point):
        """Keep the real boundaries defining a point, plus coincident axes."""
        def distance(start, end):
            dx, dy = end[0]-start[0], end[1]-start[1]
            squared = dx*dx+dy*dy
            fraction = max(0, min(1, ((point[0]-start[0])*dx+(point[1]-start[1])*dy)/squared)) if squared else 0
            return math.dist(point, (start[0]+fraction*dx, start[1]+fraction*dy))
        candidates = []
        for element in elements.values():
            if element["stage"] == 0 and element["view"] == view and element["type"] == "polyline":
                error = min(distance(first, last) for first, last in zip(element["points"], element["points"][1:]))
                if error <= .25:  # Includes the CAD polyline's sampling error.
                    candidates.append(element)
        if not candidates:
            raise RuntimeError(f"A claimed known point is not on its drawing: {view}, {point}")
        boundary_type = "visible" if any(e.get("line_type") == "visible" for e in candidates) else "hidden"
        return [e["id"] for e in candidates if e.get("line_type") in {boundary_type, "center"}]

    fixed_front = known_at("front", front(r, 0))
    fixed_top = known_at("top", top(r, 0))
    observe("read-known-views", 0, [fixed_front, fixed_top], "先看第 26 题的已知视图",
            "本题左上是主视图、左下是俯视图。先找底座、耳板和两孔，再从空白处补左视图。", "given")
    mark("mark-left-placement", 1, [dot("point-left-placement", (900, 610), "guide", 1)],
         [fixed_front, fixed_top], "先选左视图的纸面位置",
         "在主视图右侧留空，选这里作为左视后缘的竖向基准；本例在左视标题左端下方。左右留白只用于排版，不是零件尺寸。")
    draw("draw-left-placement-reference", _line("construction-left-placement-reference", [(900, 610), (900, 690)],
         "construction", "guide", 1, color=BLUE, width=.75, opacity=.35),
         ["point-left-placement"], "从选定位置向下画竖基准",
         "从刚选的纸面位置竖直向下引细线，画过俯视后缘所在的高度；这条线先确定左视图放在哪里。")
    draw("extend-top-rear-reference", _line("construction-top-rear-reference", [top(r, 0), (900, 650)],
         "construction", "guide", 1, color=BLUE, width=.75, opacity=.35),
         [fixed_top, "point-left-placement"], "沿俯视后缘向右延长",
         "从俯视图后缘右端水平向右引细线，碰到刚画的竖基准就停；两条基准已经有了交点。")
    mark("mark-miter-origin", 1, [dot("point-miter-origin", (900, 650), "guide", 1)],
         [fixed_top, "point-left-placement"], "标出转向基点",
         "在刚画的水平引线与竖基准交点轻点；俯视后缘的深度为零，这个交点就是 45° 线的起点。")
    draw("draw-miter", _line("transfer-miter", [(900, 650), (1192, 942)], "transfer", "guide", 1,
                            color=ORANGE, width=1.5, opacity=.9),
         ["point-miter-origin"], "向右下画 45° 转向线", "从转向基点起画 45° 直线；同一深度转过后，横向距离与原深度相等。")
    mark("mark-miter-label", 1, [_text("label-miter", (1184, 966), "45°", "construction", "guide", 1,
                                      color=ORANGE, size=19, anchor="middle", rotation=45)],
         ["point-miter-origin"], "记住这条转向线", "后面每个俯视深度都先水平到这条线，再竖直投向左视图。")

    rows, columns, located = {}, {}, {}

    def locate(name, x, d, z, stage, label, point_label=None):
        """Find a known height, transfer a known depth, then mark their meeting."""
        row_key, col_key = round(z, 8), round(d, 8)
        row, col = rows.get(row_key), columns.get(col_key)
        page_front, page_top, page_left = front(x, z), top(x, d), left(d, z)
        source_front = row["source"] if row else known_at("front", page_front)
        source_top = col["source"] if col else known_at("top", page_top)
        observe("find-"+name, stage, [source_front, source_top], "先找"+label,
                "先核对它在主视图中的高度，再找俯视图中的前后位置；两项都确定后再落左视点。")
        if row is None:
            front_id = "point-source-front-"+name
            mark("mark-"+name+"-front-source", stage, [dot(front_id, page_front, "front", stage)],
                 [source_front], "在主视图标出取高点", "点落在题图已有边线上；接下来只传递它的高度。")
            draw("height-"+name, _line("construction-height-"+name, [page_front, page_left],
                                      "construction", "guide", stage, color=BLUE, width=.85, opacity=.35),
                 [front_id], "从已知点水平取高", "从这个主视点向右画细水平线；同一空间点在主视和左视中高平齐。")
            row = rows[row_key] = dict(source=front_id, right=page_left[0])
        elif page_left[0] > row["right"]+_TOL:
            draw("height-"+name, _line("construction-height-"+name,
                                      [(row["right"], page_left[1]), page_left], "construction", "guide", stage,
                                      color=BLUE, width=.85, opacity=.35),
                 [row["source"]], "延长已有的等高线", "这处与已取的对应点同高，沿原水平辅助线延长到待补位置。")
            row["right"] = page_left[0]
        else:
            observe("height-"+name, stage, [row["source"]], "复用这条等高线",
                    "这个高度已经从主视图传来，保留原辅助线，不另选一个高度。")
        if col is None:
            top_id = "point-source-top-"+name
            additions = [dot(top_id, page_top, "top", stage)]
            if point_label:
                additions.append(_text("label-source-top-"+name, (page_top[0]+10, page_top[1]+17),
                                       point_label, "construction", "top", stage, color=BLUE, size=18, bold=True))
            mark("mark-"+name+"-top-source", stage, additions, [source_top], "在俯视图标出取深点",
                 "取题图真实边线上的对应点；台阶的深度要取它与半圆外缘的交点。" if point_label else
                 "这个点给出前后深度，接下来把深度转到左视图。")
            turn = [page_left[0], page_top[1]]
            draw("depth-"+name+"-horizontal", _line("construction-depth-"+name+"-horizontal",
                 [page_top, turn], "construction", "guide", stage, color=BLUE, width=.85, opacity=.40),
                 [top_id], "从俯视点水平画到 45° 线", "沿水平线到转向线，先停在交点，不直接斜连待补点。")
            turn_id = "point-turn-"+name
            mark("mark-"+name+"-turn", stage, [dot(turn_id, turn, "guide", stage)],
                 [top_id, "point-miter-origin"], "标出这次的转向点", "水平线与 45° 线相交，交点确定左视图中的深度位置。")
            draw("depth-"+name+"-vertical", _line("construction-depth-"+name+"-vertical",
                 [turn, page_left], "construction", "guide", stage, color=BLUE, width=.85, opacity=.40),
                 [turn_id, row["source"]], "从转向点竖直向上", "沿这条深度线画到已取的水平高度，交会位置就是待补点。")
            col = columns[col_key] = dict(source=top_id, turn=turn_id, top=page_left[1])
        elif page_left[1] < col["top"]-_TOL:
            draw("depth-"+name+"-vertical", _line("construction-depth-"+name+"-vertical",
                 [(page_left[0], col["top"]), page_left], "construction", "guide", stage,
                 color=BLUE, width=.85, opacity=.40),
                 [col["turn"], row["source"]], "沿原深度线继续向上", "前后位置相同，竖直投影线不换位置，只延长到新的高度。")
            col["top"] = page_left[1]
        else:
            observe("depth-"+name+"-vertical", stage, [col["turn"], col["source"]], "沿已有深度线找交点",
                    "这个深度已经转过来，沿原竖直线与当前等高线相交。")
        point_id = "point-left-"+name
        additions = [dot(point_id, page_left, "left", stage)]
        if point_label:
            additions.append(_text("label-left-"+name, (page_left[0]+10, page_left[1]-18),
                                   point_label, "construction", "left", stage, color=BLUE, size=18, bold=True))
        mark("mark-"+name+"-left", stage, additions, [row["source"], col["source"], col["turn"]],
             "轻点标出"+label, "只在等高线与深度线的交点落点；现在这个左视位置有了两条投影依据。")
        located[name] = dict(model=(d, z), id=point_id)
        return point_id

    used_hlr = set()

    def edge(name, first, last, kind, stage, title, description, extra_sources=None):
        start, end = located[first]["model"], located[last]["model"]
        for index, path in enumerate(projections["left"][kind]):
            if (kind, index) in used_hlr:
                continue
            if math.dist(path[0], start) <= _TOL and math.dist(path[-1], end) <= _TOL:
                ordered = path
            elif math.dist(path[-1], start) <= _TOL and math.dist(path[0], end) <= _TOL:
                ordered = list(reversed(path))
            else:
                continue
            used_hlr.add((kind, index))
            sources = extra_sources or [located[first]["id"], located[last]["id"]]
            return draw("draw-left-"+name, _line("left-"+kind+"-"+name, [left(*pt) for pt in ordered],
                        "solution", "left", stage, width=1.4 if kind == "hidden" else 2.5, line_type=kind),
                        sources, title, description, "solution")
        raise RuntimeError("No matching unused HLR edge: "+name)

    # Base: locate each required point before connecting the actual CAD edge.
    locate("rear-bottom", r, 0, 0, 1, "底座后端的底点")
    locate("front-bottom", 0, r, 0, 1, "底座最前端的底点")
    edge("bottom", "rear-bottom", "front-bottom", "visible", 1, "连接两个底点", "从后端底点向前端底点画底边实线；两端都已由投影定位。")
    locate("front-low", 0, r, p.h0, 1, "最前端的低台面点")
    edge("front-end", "front-bottom", "front-low", "visible", 1, "向上连接底座前端", "在同一深度位置从底点连到低台面点，形成最前端竖边。")
    locate("N", a, dn, p.h2, 1, "N 点", "N")
    locate("N-low", a, dn, p.h0, 1, "N 下方的低台面点")
    edge("low-front", "front-low", "N-low", "visible", 1, "沿低台面向后连到 N 下方", "两点同高，画水平实线；这段低台面已在高台前方露出。")
    edge("N-step", "N-low", "N", "visible", 1, "竖直连到 N 点", "保持 N 的深度不变，连接低台面与高台面。")
    locate("rear-high", b, 0, p.h2, 1, "后端高台面点")
    edge("high-base", "N", "rear-high", "visible", 1, "从 N 沿高台面向后画", "N 与后端高台面点同高，连接成高台面的可见水平边。")
    edge("rear-base", "rear-high", "rear-bottom", "visible", 1, "向下闭合底座后边", "从后端高台面点竖直连到底点，底座后端不能缺边。")
    locate("M", b, dm, p.h2, 1, "M 点", "M")
    locate("M-low", b, dm, p.h1, 1, "M 下方的台面点")
    locate("rear-mid", r, 0, p.h1, 1, "后端较低的台面点")
    edge("outer-step", "rear-mid", "M-low", "visible", 1, "连接较低一级台面", "从后端同高点画到 M 下方，得到这一级台面的可见水平边。")
    edge("M-step", "M-low", "M", "visible", 1, "从 M 下方竖直连到 M", "这条台阶竖边只连接两级台面，不能延长到底面。")

    # Ear exterior: the top opening is deliberately left undrawn until sampled.
    locate("ear-rear-crown", 0, 0, crown, 2, "耳板后端圆顶点")
    edge("ear-rear", "rear-high", "ear-rear-crown", "visible", 2, "从底座后端向上画耳板边", "保持后端深度不变，竖直连接到圆顶高度。")
    locate("ear-front-base", 0, t, p.h2, 2, "耳板前端与高台面的交点")
    locate("ear-front-crown", 0, t, crown, 2, "耳板前端圆顶点")
    edge("ear-front", "ear-front-base", "ear-front-crown", "visible", 2, "向上画耳板前边", "俯视耳板前缘给出这条边的深度；先画到圆顶高度，孔口留待取点。")

    # Hole locations are established before any new centre/hidden line appears.
    locate("axis-rear", p.transverse_radius, 0, p.centre_z, 3, "横孔轴线后端点")
    locate("axis-front", p.transverse_radius, t, p.centre_z, 3, "横孔轴线前端点")
    draw("draw-left-horizontal-axis", _line("left-axis-horizontal", [left(*pt) for pt in axes["left"][0]],
         "solution", "left", 3, line_type="center", width=.85, opacity=.85),
         [located["axis-rear"]["id"], located["axis-front"]["id"]], "轻画横孔轴线", "通过两个已定位的同高点画细点划线，略伸出耳板前后两边。", "solution")
    locate("upper-hole-rear", 0, 0, p.centre_z+p.transverse_radius, 3, "大孔上缘后端点")
    locate("upper-hole-front", 0, t, p.centre_z+p.transverse_radius, 3, "大孔上缘前端点")

    # Five explicit samples: both depth endpoints, two general points, and P.
    sample_names = ("1", "2", "P", "4", "5")
    sample_depths = (c-q, c-q/2, c, c+q/2, c+q)
    for name, d in zip(sample_names, sample_depths):
        prefix = "hole-"+name
        x = math.sqrt(max(0, q*q-(d-c)**2))
        zo = p.centre_z+math.sqrt(a*a-x*x)
        zi = p.centre_z+math.sqrt(p.transverse_radius**2-x*x)
        pt, po, pi = top(x, d), front(x, zo), front(x, zi)
        qo = [LEFT_ORIGIN[0]+SCALE*d, pt[1]]
        lo, li = left(d, zo), left(d, zi)
        known_top = known_at("top", pt)
        known_outer, known_inner = known_at("front", po), known_at("front", pi)
        sample_reason = ("取小圆的后侧深度端点。" if name == "1" else
                         "取小圆右上侧的一般点。" if name == "2" else
                         "取小圆最右点 P；它给出中间深度位置。" if name == "P" else
                         "取小圆右下侧的一般点；它与第 2 点左右位置相同、深度不同。" if name == "4" else
                         "取小圆的前侧深度端点；它与第 1 点在主视图中重合。")
        observe(prefix+"-find", 4, [known_top], "孔口取点："+name, sample_reason)
        top_id, outer_id, inner_id = ("point-"+prefix+suffix for suffix in ("-top", "-front-outer", "-front-inner"))
        label_offset = (-30, -2) if name == "1" else (-30, 2) if name == "5" else (17, 0)
        mark(prefix+"-top-mark", 4, [dot(top_id, pt, "top", 4),
             _text("label-"+prefix+"-top", (pt[0]+label_offset[0], pt[1]+label_offset[1]), name,
                   "construction", "top", 4, color=BLUE, size=16)],
             [known_top], "在小圆上轻点标记", sample_reason+"只标取点，先不连接左视曲线。")
        draw(prefix+"-x", _line("construction-"+prefix+"-x", [pt, po], "construction", "guide", 4,
             color=BLUE, width=1.0 if name == "P" else .8, opacity=.65 if name == "P" else .28),
             [top_id, known_outer, known_inner], "沿同一横向位置投到主视", "从俯视取点竖直向上，先经过大孔上弧，再到外圆顶；同一空间点在主、俯视图中长对正。")
        mark(prefix+"-front-mark", 4, [dot(outer_id, po, "front", 4), dot(inner_id, pi, "front", 4)],
             [top_id, known_outer, known_inner], "标出外、内两个取高点", "这条竖投影线与外圆顶、大孔上弧各有一个交点；两个高度分别向左视图传递。")
        for boundary, source_id, start_point, end_point in (("outer", outer_id, po, lo), ("inner", inner_id, pi, li)):
            draw(prefix+"-"+boundary, _line("construction-"+prefix+"-"+boundary, [start_point, end_point],
                 "construction", "guide", 4, color=BLUE, width=1.2 if name == "P" else .8,
                 opacity=.85 if name == "P" else .28),
                 [source_id], "水平传递"+("外圆顶" if boundary == "outer" else "大孔上弧")+"高度",
                 "从刚标出的主视交点向右画等高线；先只传高度，不猜左视曲线。")
        draw(prefix+"-depth-horizontal", _line("construction-"+prefix+"-depth-horizontal", [pt, qo],
             "construction", "guide", 4, color=BLUE, width=1.2 if name == "P" else .8,
             opacity=.85 if name == "P" else .32),
             [top_id], "把这个取点的深度画到 45° 线", "从俯视取点水平向右，落在它自己的转向点，不能借用相邻取点的深度。")
        turn_id = "point-"+prefix+"-turn"
        additions = [dot(turn_id, qo, "guide", 4)]
        if name == "P":
            additions.append(_text("label-hole-P-turn", (qo[0]+12, qo[1]+18), "Q", "construction", "guide", 4,
                                   color=BLUE, size=17))
        mark(prefix+"-turn-mark", 4, additions, [top_id, "point-miter-origin"], "轻点标出转向点",
             "水平投影与 45° 线的交点确定这一组的左视深度。")
        draw(prefix+"-depth-vertical", _line("construction-"+prefix+"-depth-vertical", [qo, lo],
             "construction", "guide", 4, color=BLUE, width=1.2 if name == "P" else .8,
             opacity=.85 if name == "P" else .32),
             [turn_id, outer_id, inner_id], "从转向点竖直向上穿过两条等高线", "同一深度线上先遇到内层高度，再遇到外层高度；这两个交会点属于同一组取点。")
        left_outer, left_inner = "point-"+prefix+"-left-outer", "point-"+prefix+"-left-inner"
        mark(prefix+"-left-mark", 4, [dot(left_outer, lo, "left", 4), dot(left_inner, li, "left", 4),
             _text("label-"+prefix+"-left", (lo[0]+(6 if name == "P" else 0), 88), name, "construction", "left", 4,
                   color=BLUE, size=15, anchor="middle")],
             [turn_id, top_id, outer_id, inner_id], "标出这一组的两个左视点",
             "分别在两条等高线与这条深度线的交点落点。五组点全部定位后，再连接曲线。")
        located[prefix+"-outer"] = dict(model=(d, zo), id=left_outer)
        located[prefix+"-inner"] = dict(model=(d, zi), id=left_inner)

    draw("draw-left-vertical-axis", _line("left-axis-vertical", [left(*pt) for pt in axes["left"][1]],
         "solution", "left", 5, line_type="center", width=.85, opacity=.85),
         [located["hole-P-outer"]["id"], located["hole-P-inner"]["id"]], "轻画竖孔轴线",
         "P 这一组位于小圆的中心深度；通过这两个已定点画细点划线，略伸出孔口范围。", "solution")
    edge("top-rear", "ear-rear-crown", "hole-1-outer", "visible", 5, "从后端圆顶点连到第 1 点",
         "这段顶部没有被小孔切去，只画到第 1 点就停笔。")
    edge("outer-curve", "hole-1-outer", "hole-5-outer", "visible", 5, "顺次通过五点连接圆顶孔口",
         "依次经过 1、2、P、4、5，平顺连接成浅凹实线。P 点切线水平；两端按定位点接合，不强求与水平顶边相切。",
         [located["hole-"+name+"-outer"]["id"] for name in sample_names])
    edge("top-front", "hole-5-outer", "ear-front-crown", "visible", 5, "从第 5 点接到前端圆顶点",
         "补齐前侧剩余的水平顶部边；中间孔口范围不画贯通水平线。")
    edge("upper-hole-rear", "upper-hole-rear", "hole-1-inner", "hidden", 5, "从大孔上缘后端画到第 1 点",
         "大孔上缘被外侧材料挡住，这一段用细虚线。")
    edge("inner-curve", "hole-1-inner", "hole-5-inner", "hidden", 5, "通过五个内层点连接相贯线",
         "依次经过内层的 1、2、P、4、5；这里是两孔相贯的被遮挡边，平顺连接成虚曲线。",
         [located["hole-"+name+"-inner"]["id"] for name in sample_names])
    edge("upper-hole-front", "hole-5-inner", "upper-hole-front", "hidden", 5, "把内层第 5 点接到前端上缘",
         "仍用虚线，只连接孔口以外的前侧水平段。")
    edge("small-hole-rear", "hole-1-outer", "hole-1-inner", "hidden", 5, "从第 1 组外层点向下画孔壁",
         "从圆顶孔口端点竖直向下画虚线，到大孔上缘的内层点即停止。")
    edge("small-hole-front", "hole-5-outer", "hole-5-inner", "hidden", 5, "从第 5 组外层点向下画孔壁",
         "另一侧同样从外层点向下画到内层点，不能继续穿过大孔向下延长。")

    locate("ear-front-low", 0, t, p.h0, 6, "耳板前端的低台面点")
    edge("base-hidden-vertical", "ear-front-low", "ear-front-base", "hidden", 6, "补耳板前端被挡住的竖边",
         "从低台面点连到高台面点；这段位于高台后面，用虚线。")
    edge("base-hidden-horizontal", "ear-front-low", "N-low", "hidden", 6, "从耳板前端连到 N 下方",
         "这段中央低台面被高台挡住，用水平虚线；过了 N 才接已画的可见实线。")
    locate("lower-hole-rear", 0, 0, p.centre_z-p.transverse_radius, 6, "大孔下缘后端点")
    locate("lower-hole-front", 0, t, p.centre_z-p.transverse_radius, 6, "大孔下缘前端点")
    edge("lower-hole", "lower-hole-rear", "lower-hole-front", "hidden", 6, "连接大孔下缘的两个点",
         "两端同高，画水平虚线；它是横孔下缘的被遮挡投影，不是底座台阶。")
    observe("check-complete", 6,
            [located[name]["id"] for name in ("M", "N", "hole-P-outer", "hole-P-inner")],
            "最后沿对应点检查一次", "检查 M、N 台阶位置、孔口五组点和虚线端点；每条左视边都应能沿保留的辅助线回到已知图。", "solution")
    if len(used_hlr) != sum(len(projections["left"][kind]) for kind in ("hidden", "visible")):
        raise RuntimeError("The timeline omitted a real left-view HLR edge.")

    # Static exports and the player share this painter order: hidden first,
    # axes next, then all visible object contours. Marks stay on top.
    def painter_order(element):
        if element["type"] in {"point", "text"}:
            return 4
        if element["layer"] in {"construction", "transfer"}:
            return 0
        return 1 if element.get("line_type") == "hidden" else 2 if element.get("line_type") == "center" else 3

    title = "第 26 题：跟着投影逐笔补左视图"
    scene = dict(version=1, title=title, width=1720, height=1100,
                 elements=sorted(elements.values(), key=painter_order))
    lesson = dict(
        version=1, title=title,
        subtitle="本题由已知主、俯视图补左视：找点、取高、转深、落点，再连一条边。",
        scene=scene,
        timeline=dict(version=1, actions=actions),
        steps=[
            dict(id="given", stage=0, disclosure="given", title="读第 26 题的已知视图",
                 description="本题已给主视图和俯视图。四幅视图一直放在同一张图纸上，左视图从空白开始。"),
            dict(id="base", stage=1, disclosure="construction", title="逐点定位并连接底座",
                 description="逐次找主视高度和俯视深度，经过 45° 线转向，标出交点，再连接已有依据的底座边。"),
            dict(id="ear", stage=2, disclosure="construction", title="定位耳板前后边",
                 description="沿已知后缘及耳板前缘传递深度，再从主视圆顶取高，定位耳板边的端点。"),
            dict(id="axes", stage=3, disclosure="construction", title="定位横孔轴线与上缘",
                 description="孔轴和大孔上缘分别从主视图对应点取高；两端定位后才画所需中心线。"),
            dict(id="samples", stage=4, disclosure="construction", title="逐个完成孔口五组取点",
                 description="展示小圆两个深度端点、两个一般点和最右点 P。每一组都从俯视取横向位置，在主视取外、内高度，再转深度得到两个左视点。"),
            dict(id="curves", stage=5, disclosure="solution", title="通过已定点逐笔连接孔口",
                 description="五组点全部确定后，依次补顶部两端、孔口曲线、大孔上缘和小孔壁，并分别判断可见与遮挡。"),
            dict(id="hidden", stage=6, disclosure="solution", title="补遮挡边并核对",
                 description="继续定位中央低台面的遮挡端点及大孔下缘，逐笔补全虚线，再沿保留的投影线核对。"),
        ],
        views={
            "front": dict(label="主视", bounds=[45, 40, 620, 460]),
            "top": dict(label="俯视", bounds=[45, 570, 620, 410]),
            "left": dict(label="左视", bounds=[865, 40, 340, 460]),
            "iso": dict(label="轴测", bounds=[1200, 535, 495, 530]),
            "guide": dict(label="投影", bounds=[330, 80, 880, 900]),
        },
        initial_stage=0,
        note="原图未标尺寸，本题采用一致比例模型；三正投影同尺度，轴测图独立等比适配。先确定题图实际已给的视图，再选择对应的投影路线。",
    )
    return lesson, shape


def build_lesson():
    """Return the original scene/timeline API, without adding file side effects."""
    return build_example()[0]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="交互 HTML 的绝对输出路径。")
    parser.add_argument("--json", dest="json_path", type=Path, help="课件 JSON 的绝对输出路径。")
    args = parser.parse_args(argv)
    if not args.out and not args.json_path:
        parser.error("请提供 --out 或 --json 输出路径。")
    for path in (args.out, args.json_path):
        if path is not None and not path.is_absolute():
            parser.error("输出路径必须是绝对路径。")
    try:
        if __package__:
            from .interactive_lesson import write_lesson
            from .mesh_export import attach_step_model
            from .step_export import export_step
            from .example_ear_model import DEFAULT_PARAMETERS
        else:
            from interactive_lesson import write_lesson
            from mesh_export import attach_step_model
            from step_export import export_step
            from example_ear_model import DEFAULT_PARAMETERS
        lesson, shape = build_example()
        step_path = (args.out or args.json_path).with_suffix(".step")
        report = export_step(
            shape, step_path, backend="ocp", source_mode="proportional",
            assumptions=[f"第26题原图无尺寸；底座半径采用{DEFAULT_PARAMETERS.base_radius:g} mm名义尺度，其余按图中比例重建，仅供学习。"],
        )
        lesson = attach_step_model(lesson, step_path)
        outputs = [str(step_path), str(step_path) + ".validation.json"]
        if args.json_path:
            args.json_path.parent.mkdir(parents=True, exist_ok=True)
            args.json_path.write_text(json.dumps(lesson, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
            outputs.append(str(args.json_path))
        if args.out:
            outputs.append(write_lesson(lesson, args.out))
    except (ImportError, ValueError, RuntimeError, OSError) as exc:
        if __package__:
            from .runtime_support import cli_error
        else:
            from runtime_support import cli_error
        parser.exit(2, cli_error(exc, "cad"))
    print(json.dumps({"files": outputs, "status": report["status"], "backend": "ocp"}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
