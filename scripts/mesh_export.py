"""Tessellate an exact BRep for the offline teaching viewer; STEP stays exact.

The viewer mesh is a display approximation, never a source of projected answers.
Coordinates are not rescaled, so the mesh, STEP and drawing share world axes.
"""
from __future__ import annotations

# BEGIN OFFLINE COURSE SOURCE
if __package__:
    from .release_support import source_path as _course_source_path
else:
    from release_support import source_path as _course_source_path
__file__ = _course_source_path(__file__)
# END OFFLINE COURSE SOURCE
import base64
import copy
import hashlib
import json
import math
from numbers import Real
from pathlib import Path
import re


def validate_primitives_model(model):
    """Validate exact point/line/plane teaching geometry without a CAD runtime.

    Version 2 is deliberately separate from the version-1 BRep mesh contract.
    Bounds may collapse on any axis, including all three for one point. Screen
    marker sizes never alter these coordinates or create a geometric solid.
    Faces are simple convex coplanar polygons, with no repeated closing point.
    """
    def number(value, label):
        if isinstance(value, bool) or not isinstance(value, Real):
            raise ValueError(f"{label} must be a finite real number")
        try:
            value = float(value)
        except (OverflowError, ValueError):
            raise ValueError(f"{label} must be a finite real number") from None
        if not math.isfinite(value):
            raise ValueError(f"{label} must be a finite real number")
        return value

    def point(value, label):
        if not isinstance(value, (list, tuple)) or len(value) != 3:
            raise ValueError(f"{label} must have three coordinates")
        return tuple(number(x, label) for x in value)

    def identifier(value, label):
        if not isinstance(value, str) or not value or re.search(r"\s", value):
            raise ValueError(f"{label} must be a nonempty ID without whitespace")

    def cross(a, b):
        return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])

    def subtract(a, b):
        return tuple(x-y for x, y in zip(a, b))

    def dot(a, b):
        return sum(x*y for x, y in zip(a, b))

    def convex_face(points, label):
        scale = max(math.dist(points[0], p) for p in points)
        if not math.isfinite(scale) or scale <= 0:
            raise ValueError(f"{label} must have nonzero area")
        normalized = [tuple(x/scale for x in subtract(p, points[0])) for p in points]
        normal = None
        for a, b in zip(normalized[1:], normalized[2:]):
            candidate = cross(a, b)
            length = math.hypot(*candidate)
            if length > 1e-10:
                normal = tuple(x/length for x in candidate)
                break
        if normal is None:
            raise ValueError(f"{label} must have nonzero area")
        if any(abs(dot(p, normal)) > 1e-7 for p in normalized):
            raise ValueError(f"{label} must be coplanar")
        for i, a in enumerate(normalized):
            b = normalized[(i+1) % len(normalized)]
            edge = subtract(b, a)
            if math.hypot(*edge) <= 1e-12:
                raise ValueError(f"{label} has repeated or degenerate vertices")
            # Every polygon vertex must be on the same side of every directed
            # boundary edge. This also rejects self-crossing star polygons.
            if any(dot(cross(edge, subtract(p, a)), normal) < -1e-8 for p in normalized):
                raise ValueError(f"{label} must be a simple convex polygon")

    if (not isinstance(model, dict) or type(model.get("version")) is not int
            or model["version"] != 2 or model.get("kind") != "primitives"):
        raise ValueError("Teaching model3d requires version 2 and kind primitives")
    if model.get("unit") != "mm":
        raise ValueError("Teaching model3d coordinates must use millimetres")
    if model.get("source_mode") not in ("dimensioned", "proportional"):
        raise ValueError("Teaching model3d source_mode must be explicit")
    if "label" in model and not isinstance(model["label"], str):
        raise ValueError("Teaching model3d label must be text")
    if "step_attachment" in model:
        raise ValueError("Primitive teaching geometry cannot claim a verified solid STEP attachment")
    bounds = model.get("bounds")
    if not isinstance(bounds, list) or len(bounds) != 6:
        raise ValueError("Teaching model3d bounds must contain six values")
    bounds = [number(value, "Teaching model3d bounds") for value in bounds]
    spans = [bounds[i+3]-bounds[i] for i in range(3)]
    if any(not math.isfinite(span) or span < 0 for span in spans):
        raise ValueError("Teaching model3d bounds must have nonnegative finite spans")
    if not math.isfinite(math.hypot(*spans)):
        raise ValueError("Teaching model3d bounds are too large")
    tolerance = max(max(spans), 1)*1e-9
    identifiers, vertex_count = set(), 0
    for kind in ("points", "lines", "faces"):
        primitives = model.get(kind)
        if not isinstance(primitives, list) or len(primitives) > 10000:
            raise ValueError(f"Teaching model3d {kind} must be a bounded list")
        for i, primitive in enumerate(primitives):
            label = f"Teaching model3d {kind}[{i}]"
            if not isinstance(primitive, dict):
                raise ValueError(f"{label} must be an object")
            identifier(primitive.get("id"), label + ".id")
            if primitive["id"] in identifiers:
                raise ValueError("Teaching primitive IDs must be unique across points, lines and faces")
            identifiers.add(primitive["id"])
            if primitive.get("role") not in ("object", "projection", "construction"):
                raise ValueError(f"{label}.role must be object, projection or construction")
            if "action_id" in primitive:
                identifier(primitive["action_id"], label + ".action_id")
            if "plane_name" in primitive:
                if not isinstance(primitive['plane_name'], str) or not re.fullmatch(r'[VHW](?:[1-9][0-9]*)?', primitive['plane_name']):
                    raise ValueError(label + '.plane_name must name a projection plane')
            if 'projection_stage' in primitive and (type(primitive['projection_stage']) is not int or primitive['projection_stage'] < 0):
                raise ValueError(label + '.projection_stage must be a nonnegative integer')
            if 'is_result' in primitive and type(primitive['is_result']) is not bool:
                raise ValueError(label + '.is_result must be boolean')
            if 'motion' in primitive:
                motion = primitive['motion']
                if not isinstance(motion, dict) or motion.get('kind') != 'erect_plane' or 'action_id' not in primitive:
                    raise ValueError(label + '.motion requires an action-bound erect_plane animation')
                point(motion.get('origin'), label + '.motion.origin')
                axis = point(motion.get('axis'), label + '.motion.axis')
                if abs(math.hypot(*axis) - 1) > 1e-8:
                    raise ValueError(label + '.motion.axis must be normalized')
                if abs(abs(number(motion.get('start_angle'), label + '.motion.start_angle')) - math.pi/2) > 1e-8:
                    raise ValueError(label + '.motion erects a new plane through a right angle')
            if "label" in primitive and not isinstance(primitive["label"], str):
                raise ValueError(f"{label}.label must be text")
            if "color" in primitive and (not isinstance(primitive["color"], str)
                    or re.fullmatch(r"#[0-9a-fA-F]{6}", primitive["color"]) is None):
                raise ValueError(f"{label}.color must be a six-digit hex color")
            for key, maximum in (("size_px", 40), ("width_px", 8), ("opacity", 1)):
                if key in primitive and not 0 < number(primitive[key], label + "." + key) <= maximum:
                    raise ValueError(f"{label}.{key} must be positive and at most {maximum}")
            if kind == "points":
                coordinates = [point(primitive.get("at"), label + ".at")]
            else:
                coordinates = primitive.get("points")
                minimum = 3 if kind == "faces" else 2
                if not isinstance(coordinates, list) or not minimum <= len(coordinates) <= 20000:
                    raise ValueError(f"{label}.points must have between {minimum} and 20000 vertices")
                coordinates = [point(p, label + ".points") for p in coordinates]
                if kind == "lines":
                    length = sum(math.dist(a, b) for a, b in zip(coordinates, coordinates[1:]))
                    if not math.isfinite(length) or length <= 0:
                        raise ValueError(f"{label} must have positive finite length")
                else:
                    convex_face(coordinates, label)
            vertex_count += len(coordinates)
            if vertex_count > 100000:
                raise ValueError("Teaching model3d has too many vertices for the offline viewer")
            for coordinate in coordinates:
                if any(not bounds[j]-tolerance <= value <= bounds[j+3]+tolerance for j, value in enumerate(coordinate)):
                    raise ValueError(f"{label} coordinates are outside model3d bounds")
    if not identifiers:
        raise ValueError("Teaching model3d must contain at least one primitive")
    stages = model.get('projection_stages')
    if stages is not None:
        if not isinstance(stages, list) or not 2 <= len(stages) <= 16:
            raise ValueError('projection_stages must contain an original system and actual changes')
        stage_ids = set()
        for i, stage in enumerate(stages):
            if not isinstance(stage, dict):
                raise ValueError('projection_stages entries must be objects')
            identifier(stage.get('id'), 'projection stage id')
            if stage['id'] in stage_ids:
                raise ValueError('projection stage IDs must be unique')
            stage_ids.add(stage['id'])
            if not isinstance(stage.get('label'), str) or not stage['label']:
                raise ValueError('projection stage label is required')
            names = stage.get('planes')
            if not isinstance(names, list) or len(names) != 2 or len(set(names)) != 2 or any(not isinstance(n, str) or not re.fullmatch(r'[VHW](?:[1-9][0-9]*)?', n) for n in names):
                raise ValueError('projection stage must contain two distinct named planes')
            if i:
                identifier(stage.get('start_action_id'), 'projection stage start action')
                identifier(stage.get('end_action_id'), 'projection stage end action')
        for event in model.get('projection_events',[]):
            if not isinstance(event,dict):raise ValueError('Projection event must be an object')
            identifier(event.get('action_id'),'projection event action')
            if type(event.get('stage_index')) is not int or not 0<=event['stage_index']<len(stages):
                raise ValueError('Projection event must reference a valid system generation')
            if not isinstance(event.get('label',''),str):raise ValueError('Projection event label must be text')


def primitive_model_payload(model, *, action_ids=None, include_auxiliary=True):
    """Copy only viewer-consumed fields and bindings allowed in this export."""
    result = {key: copy.deepcopy(model[key]) for key in
              ("version", "kind", "label", "unit", "source_mode", "bounds") if key in model}
    common = ("id", "role", "color", "action_id", "plane_name", "projection_stage", "motion", "is_result")
    fields = {"points": common + ("at", "label", "size_px"),
              "lines": common + ("points", "width_px"),
              "faces": common + ("points", "opacity")}
    for kind, keys in fields.items():
        result[kind] = [{key: copy.deepcopy(primitive[key]) for key in keys if key in primitive}
                        for primitive in model[kind]
                        if (include_auxiliary or primitive["role"] == "object" or primitive.get('is_result'))
                        and ("action_id" not in primitive or action_ids is None
                             or primitive["action_id"] in action_ids)]
    if include_auxiliary and 'projection_stages' in model:
        stages = [copy.deepcopy(s) for s in model['projection_stages']
                  if 'start_action_id' not in s or action_ids is None or
                  (s['start_action_id'] in action_ids and s['end_action_id'] in action_ids)]
        if len(stages) > 1:
            result['projection_stages'] = stages
            result['projection_events'] = [copy.deepcopy(e) for e in model.get('projection_events',[])
                                            if action_ids is None or e['action_id'] in action_ids]
    return result


def mesh_from_shape(shape, deflection=None, angular_deflection=0.16):
    try:
        import cadquery as cq
    except ImportError as exc:
        raise RuntimeError("Offline model meshing requires CadQuery/OCP in the generation environment") from exc
    from OCP.BRep import BRep_Tool
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    from OCP.TopAbs import TopAbs_REVERSED
    from OCP.TopLoc import TopLoc_Location
    from OCP.GCPnts import GCPnts_QuasiUniformDeflection
    if not isinstance(shape, cq.Shape):
        shape = cq.Shape.cast(shape)
    if not shape.isValid() or not shape.Solids():
        raise ValueError('Viewer input must be a valid BRep solid')
    box=shape.BoundingBox()
    diagonal=math.hypot(box.xlen,box.ylen,box.zlen)
    tol=diagonal/1600 if deflection is None else float(deflection)
    if not math.isfinite(tol) or tol<=0 or not math.isfinite(angular_deflection) or angular_deflection<=0:
        raise ValueError('Tessellation tolerances must be positive and finite')
    BRepMesh_IncrementalMesh(shape.wrapped,tol,False,angular_deflection,True)
    positions=[];normals=[];edge_positions=[]
    faces=shape.Faces()
    for face in faces:
        location=TopLoc_Location()
        tri=BRep_Tool.Triangulation_s(face.wrapped,location)
        if tri is None:raise RuntimeError('A BRep face could not be triangulated')
        transform=location.Transformation()
        verts=[None]+[tuple(tri.Node(i).Transformed(transform).Coord()) for i in range(1,tri.NbNodes()+1)]
        sums=[[0.,0.,0.] for _ in verts]
        indices=[]
        reverse=face.wrapped.Orientation()==TopAbs_REVERSED
        for i in range(1,tri.NbTriangles()+1):
            a,b,c=tri.Triangle(i).Get()
            if reverse:b,c=c,b
            pa,pb,pc=verts[a],verts[b],verts[c]
            u=[pb[j]-pa[j] for j in range(3)];v=[pc[j]-pa[j] for j in range(3)]
            n=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]]
            if math.hypot(*n)<diagonal*diagonal*1e-16:continue
            indices.append((a,b,c))
            for k in (a,b,c):
                for j in range(3):sums[k][j]+=n[j]
        unit=[]
        for n in sums:
            length=math.hypot(*n)
            unit.append([x/length for x in n] if length else [0.,0.,1.])
        for ids in indices:
            for i in ids:
                positions.extend(verts[i]);normals.extend(unit[i])
    for edge in shape.Edges():
        if any(BRep_Tool.IsClosed_s(edge.wrapped,face.wrapped) for face in faces):
            continue  # Cylinder/sphere parameter seams are not physical edges.
        curve=edge._geomAdaptor();length=edge.Length()
        if length<diagonal*1e-10:continue
        sampler=GCPnts_QuasiUniformDeflection(curve,min(tol,length/24),curve.FirstParameter(),curve.LastParameter())
        if not sampler.IsDone():raise RuntimeError('Cannot sample BRep edge')
        pts=[tuple(sampler.Value(i).Coord()) for i in range(1,sampler.NbPoints()+1)]
        for a,b in zip(pts,pts[1:]):edge_positions.extend(a);edge_positions.extend(b)
    def rounded(values):return [round(float(x),7) for x in values]
    return {'version':1,'label':'同一实体的三维模型','positions':rounded(positions),'normals':rounded(normals),
            'edge_positions':rounded(edge_positions),'bounds':rounded([box.xmin,box.ymin,box.zmin,box.xmax,box.ymax,box.zmax]),
            'unit':'mm','triangle_count':len(positions)//9,'edge_segment_count':len(edge_positions)//6,
            'linear_deflection':tol,'angular_deflection':angular_deflection}


def attach_step_model(lesson, step_path, validation_path=None, deflection=None):
    """Attach the mesh and verified exact STEP bytes, preserving the given lesson.

    The caller is responsible for obtaining all drawing views from this same
    modeled shape. The report is verified against the exact attached bytes.
    """
    if __package__:
        from .step_export import read_step
    else:
        from step_export import read_step
    path=Path(step_path)
    report_path=Path(validation_path) if validation_path else path.with_suffix(path.suffix+'.validation.json')
    report=json.loads(report_path.read_text(encoding='utf-8'))
    data=path.read_bytes()
    if report.get('status')!='passed' or report.get('sha256')!=hashlib.sha256(data).hexdigest():
        raise ValueError('STEP attachment requires a passing validation report for these exact bytes')
    shape=read_step(path,backend='ocp')
    # read_step's public return is a native shape; keep this adapter explicit.
    if isinstance(shape,tuple):shape=shape[0]
    model=mesh_from_shape(shape,deflection)
    model['step_attachment']={'filename':path.name,'base64':base64.b64encode(data).decode('ascii'),
       'sha256':report['sha256'],'byte_count':len(data),'source_mode':report['source_mode'],
       'assumptions':report.get('assumptions',[]),'verification_status':'passed'}
    model['source_mode']=report['source_mode']
    result=copy.deepcopy(lesson);result['model3d']=model
    return result
