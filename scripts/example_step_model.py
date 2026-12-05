#!/usr/bin/env python3
"""Build a dimensioned teaching bracket with either optional CAD binding."""

# BEGIN OFFLINE COURSE SOURCE
if __package__:
    from .release_support import source_path as _course_source_path
else:
    from release_support import source_path as _course_source_path
__file__ = _course_source_path(__file__)
# END OFFLINE COURSE SOURCE
import argparse
import importlib
import json
from pathlib import Path

if __package__:
    from .step_export import Kernel, export_step
else:
    from step_export import Kernel, export_step


def build_model(backend="auto"):
    kernel = Kernel(backend)
    gp = importlib.import_module(kernel.prefix + ".gp")
    prim = importlib.import_module(kernel.prefix + ".BRepPrimAPI")
    boolean = importlib.import_module(kernel.prefix + ".BRepAlgoAPI")
    def box(x, y, z, dx, dy, dz):
        return prim.BRepPrimAPI_MakeBox(gp.gp_Pnt(x, y, z), dx, dy, dz).Shape()
    def combine(kind, first, second):
        op = getattr(boolean, kind)(first, second)
        op.Build()
        if not op.IsDone():
            raise RuntimeError("teaching model Boolean operation failed")
        return op.Shape()
    shape = combine("BRepAlgoAPI_Fuse", box(0, 0, 0, 100, 70, 12), box(20, 50, 12, 60, 20, 60))
    axis = gp.gp_Ax2(gp.gp_Pnt(50, 49, 48), gp.gp_Dir(0, 1, 0))
    hole = prim.BRepPrimAPI_MakeCylinder(axis, 14, 22).Shape()
    shape = combine("BRepAlgoAPI_Cut", shape, hole)
    for x in (16, 84):
        axis = gp.gp_Ax2(gp.gp_Pnt(x, 18, -1), gp.gp_Dir(0, 0, 1))
        hole = prim.BRepPrimAPI_MakeCylinder(axis, 4, 14).Shape()
        shape = combine("BRepAlgoAPI_Cut", shape, hole)
    kernel.metrics(shape)
    return shape, kernel.backend


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--backend", choices=("auto", "pythonocc", "ocp"), default="auto")
    args = parser.parse_args(argv)
    try:
        shape, backend = build_model(args.backend)
        report = export_step(shape, args.out, backend=backend, source_mode="dimensioned")
    except (ImportError, ValueError, TypeError, RuntimeError, OSError) as exc:
        if __package__:
            from .runtime_support import cli_error
        else:
            from runtime_support import cli_error
        parser.exit(2, cli_error(exc, "pythonocc" if args.backend == "pythonocc" else "step"))
    print(json.dumps({"step": str(args.out), "status": report["status"], "backend": backend,
                      "solid_count": report["after"]["solid_count"], "volume_mm3": report["after"]["volume_mm3"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
