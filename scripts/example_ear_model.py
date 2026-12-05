#!/usr/bin/env python3
"""One exact solid for the undimensioned stepped-base and ear example (题 26).

The numbers describe a consistent proportional reconstruction, not recovered
millimetre dimensions.  World x points right, y points back and z points up;
the drawing's forward depth is d = -y.  All orthographic and axonometric views
must be derived from this same solid, rather than separate 2-D outlines.

The base footprint is x**2 + d**2 <= R**2, d >= 0.  Its central band has
height h0, the next two bands height h2, and the outer bands height h1.
The rear ear occupies 0 <= d <= T and |x| <= A: it starts at z=h0,
has straight sides up to z=Z, then the upper semicircle
x**2 + (z-Z)**2 = A**2.  A transverse cylinder of radius r passes through
the ear along y.  A vertical cylinder of radius q, centred at d=T/2,
starts at z=Z and opens through the crown.  Its lower end lies entirely
inside the transverse-hole void; it must not be extended through the base.

CadQuery/OCP retains the exact planar/cylindrical faces and their intersection
curves.  No sampled mesh, pre-drawn hidden lines, external fonts or bundled
dependencies are used here.  Requires an available CadQuery installation.

Usage::

    python example_ear_model.py                   # validate, print JSON
    python example_ear_model.py --out /path/ear.step

STEP exchange software may assign a length unit to the numeric coordinates;
this does not turn the source photograph into a dimensioned drawing.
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
from dataclasses import asdict, dataclass
import json
import math
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import cadquery as cq


@dataclass(frozen=True)
class EarParameters:
    """Proportional parameters; defaults reproduce the stated example."""

    base_radius: float = 160.0
    ear_radius: float = 80.0
    step_edge: float = 120.0
    ear_depth: float = 75.0
    h0: float = 40.0
    h1: float = 55.0
    h2: float = 85.0
    centre_z: float = 120.0
    transverse_radius: float = 50.0
    vertical_radius: float = 25.0

    def check(self) -> None:
        """Keep the same topology when editing this particular example."""
        if not all(math.isfinite(value) for value in asdict(self).values()):
            raise ValueError("All model parameters must be finite.")
        if not 0 < self.ear_radius < self.step_edge < self.base_radius:
            raise ValueError("Require 0 < ear_radius < step_edge < base_radius.")
        if not 0 < self.h0 < self.h1 < self.h2 < self.centre_z:
            raise ValueError("Require 0 < h0 < h1 < h2 < centre_z.")
        if not 0 < self.vertical_radius < self.transverse_radius < self.ear_radius:
            raise ValueError("Require 0 < vertical_radius < transverse_radius < ear_radius.")
        if self.centre_z - self.transverse_radius <= self.h0:
            raise ValueError("The transverse hole must remain above the low base.")
        if not 2 * self.vertical_radius < self.ear_depth:
            raise ValueError("The vertical hole must lie between the two ear faces.")
        if self.ear_depth >= math.sqrt(self.base_radius**2 - self.ear_radius**2):
            raise ValueError("The complete ear footprint must fit on the semicircular base.")


DEFAULT_PARAMETERS = EarParameters()


def _semicircle_prism(radius: float, z: float, height: float) -> cq.Shape:
    """Extrude an exact semicircle toward +z; its curved side lies at y < 0."""
    import cadquery as cq
    return (
        cq.Workplane("XY", origin=(0, 0, z))
        .moveTo(-radius, 0)
        .lineTo(radius, 0)
        .threePointArc((0, -radius), (-radius, 0))
        .close()
        .extrude(height)
        .val()
    )


def build_model(parameters: EarParameters = DEFAULT_PARAMETERS) -> cq.Shape:
    """Return a cleaned, valid, single closed BRep solid for all its views.

    The optional parameters are for deliberate proportional variations.  The
    no-argument call is the verified example; it does not recover source sizes.
    """
    import cadquery as cq
    p = parameters
    p.check()
    r, a, b, t = p.base_radius, p.ear_radius, p.step_edge, p.ear_depth

    # A common low slab guarantees connectivity.  Add only the material above
    # it in the four side bands, clipped to the same semicircular footprint.
    base = _semicircle_prism(r, 0, p.h0)
    upper = {h: _semicircle_prism(r, p.h0, h - p.h0) for h in (p.h1, p.h2)}
    bands = []
    for x0, x1, height in (
        (-r, -b, p.h1), (-b, -a, p.h2),
        (a, b, p.h2), (b, r, p.h1),
    ):
        clip = cq.Solid.makeBox(x1 - x0, r, height - p.h0, (x0, -r, p.h0))
        bands.append(upper[height].intersect(clip))

    # CadQuery's XZ plane has local vertical +z and normal -y, so a positive
    # extrusion places the ear at d in [0, T], with its rear face at y=0.
    ear = (
        cq.Workplane("XZ")
        .moveTo(-a, p.h0)
        .lineTo(a, p.h0)
        .lineTo(a, p.centre_z)
        .threePointArc((0, p.centre_z + a), (-a, p.centre_z))
        .close()
        .extrude(t)
        .val()
    )
    body = base.fuse(*bands, ear).clean()

    # Slight overrun avoids coincident cutter end faces.  The vertical cutter
    # deliberately starts at the transverse axis height, within that void.
    overrun = r / 100.0
    transverse = cq.Solid.makeCylinder(
        p.transverse_radius, t + 2 * overrun,
        (0, overrun, p.centre_z), (0, -1, 0),
    )
    vertical = cq.Solid.makeCylinder(
        p.vertical_radius, a + overrun,
        (0, -t / 2, p.centre_z), (0, 0, 1),
    )
    result = body.cut(transverse, vertical).clean()
    solids = result.Solids()
    if not result.isValid() or len(solids) != 1:
        raise RuntimeError("The example did not produce one valid solid.")
    solid = solids[0]
    if not all(shell.Closed() for shell in solid.Shells()):
        raise RuntimeError("The example has an open boundary shell.")
    return solid


def centerlines(
    parameters: EarParameters = DEFAULT_PARAMETERS,
) -> dict[str, list[list[tuple[float, float]]]]:
    """Return only the two hole-axis centre lines for each orthographic view.

    Coordinates have projection Y pointing up: front=(x,z), top=(x,y_world),
    left=(d,z).  Thus the top view's forward depth is negative projection Y.
    There are no axonometric centre lines or object/outline edges here.
    """
    p = parameters
    p.check()
    extension = 0.075 * p.base_radius
    crown = p.centre_z + p.ear_radius
    c = p.ear_depth / 2
    return {
        "front": [
            [(0, -extension), (0, crown + extension)],
            [(-p.ear_radius - extension, p.centre_z), (p.ear_radius + extension, p.centre_z)],
        ],
        "top": [
            [(0, extension), (0, -p.base_radius - extension)],
            [(-p.vertical_radius - extension, -c), (p.vertical_radius + extension, -c)],
        ],
        "left": [
            [(-extension, p.centre_z), (p.ear_depth + extension, p.centre_z)],
            [(c, p.centre_z + p.transverse_radius - extension), (c, crown + extension)],
        ],
    }


def _expected_volume(p: EarParameters) -> float:
    """Independent sectional volume, with a smooth 1-D hole integral."""
    r, a, b, t = p.base_radius, p.ear_radius, p.step_edge, p.ear_depth

    def area_to(x: float) -> float:
        return (x * math.sqrt(max(0, r*r - x*x)) + r*r * math.asin(x/r)) / 2

    base = 2 * (
        p.h0 * area_to(a)
        + p.h2 * (area_to(b) - area_to(a))
        + p.h1 * (area_to(r) - area_to(b))
    )
    ear = (2*a*(p.centre_z - p.h0) + math.pi*a*a/2) * t
    transverse = math.pi * p.transverse_radius**2 * t

    # The extra vertical-hole removal is the gap between the upper outer and
    # inner cylinders, integrated over the small circular footprint.  Use
    # x=q*sin(theta) to remove the square-root endpoint singularity.
    q, h = p.vertical_radius, p.transverse_radius
    n = 512
    step = math.pi / (2*n)

    def integrand(theta: float) -> float:
        x = q * math.sin(theta)
        return 4*q*q * math.cos(theta)**2 * (math.sqrt(a*a-x*x) - math.sqrt(h*h-x*x))

    weights = sum((4 if i % 2 else 2) * integrand(i*step) for i in range(1, n))
    vertical_extra = step / 3 * (integrand(0) + weights + integrand(math.pi/2))
    return base + ear - transverse - vertical_extra


def validate_model(
    model: cq.Shape,
    parameters: EarParameters = DEFAULT_PARAMETERS,
) -> dict:
    """Check topology, extents, volume and interior/exterior witness points."""
    p = parameters
    p.check()
    solids = model.Solids()
    if model.isNull() or not model.isValid() or len(solids) != 1:
        raise ValueError("Expected one valid non-null solid.")
    solid = solids[0]
    if not all(shell.Closed() for shell in solid.Shells()):
        raise ValueError("Every boundary shell must be closed.")

    bbox = solid.BoundingBox()
    actual_bounds = (bbox.xmin, bbox.xmax, bbox.ymin, bbox.ymax, bbox.zmin, bbox.zmax)
    expected_bounds = (-p.base_radius, p.base_radius, -p.base_radius, 0, 0, p.centre_z+p.ear_radius)
    tolerance = p.base_radius * 1e-7
    if any(abs(actual-expected) > tolerance for actual, expected in zip(actual_bounds, expected_bounds)):
        raise ValueError(f"Unexpected bounding box: {actual_bounds!r}")
    # Explicit adaptive integration matters for faces trimmed by the two
    # intersecting cylinders; the default Volume() is less accurate here.
    volume = solid.Volume(tol=1e-9)
    expected_volume = _expected_volume(p)
    if volume <= 0 or not math.isclose(volume, expected_volume, rel_tol=1e-7, abs_tol=1e-5):
        raise ValueError(f"Volume mismatch: BRep={volume}, sectional={expected_volume}")

    high_x = (p.ear_radius + p.step_edge) / 2
    outer_x = (p.step_edge + p.base_radius) / 2
    high_d = math.sqrt(p.base_radius**2 - high_x**2) / 4
    outer_d = math.sqrt(p.base_radius**2 - outer_x**2) / 4
    front_d = (p.ear_depth + p.base_radius) / 2
    c = p.ear_depth / 2
    upper_z = p.centre_z + (p.transverse_radius+p.ear_radius)/2
    samples = (
        ("low_base_in_front", (0, -front_d, p.h0/2), True),
        ("above_low_base", (0, -front_d, (p.h0+p.h1)/2), False),
        ("base_below_vertical_hole", (0, -c, p.h0/2), True),
        ("ear_below_transverse_hole", (0, -c, (p.h0+p.centre_z-p.transverse_radius)/2), True),
        ("high_step", (high_x, -high_d, (p.h0+p.h2)/2), True),
        ("above_high_step", (high_x, -high_d, (p.h2+p.centre_z)/2), False),
        ("outer_step", (outer_x, -outer_d, (p.h0+p.h1)/2), True),
        ("above_outer_step", (outer_x, -outer_d, (p.h1+p.h2)/2), False),
        ("ear_beside_transverse_hole", ((p.transverse_radius+p.ear_radius)/2, -c, p.centre_z), True),
        ("crown_behind_vertical_hole", (0, -(c-p.vertical_radius)/2, upper_z), True),
        ("transverse_hole_centre", (0, -c, p.centre_z), False),
        ("transverse_hole_near_front", (0, -0.95*p.ear_depth, p.centre_z), False),
        ("vertical_hole_above_transverse", (0, -c, upper_z), False),
        ("outside_semicircle", (0.9*p.base_radius, -0.9*p.base_radius, p.h0/2), False),
        ("behind_rear_face", (0, 0.1*p.base_radius, p.h0/2), False),
    )
    for name, point, expected_inside in samples:
        if solid.isInside(point, tolerance=tolerance) != expected_inside:
            raise ValueError(f"Material/void witness failed: {name}, point={point!r}")

    return {
        "valid": True,
        "solid_count": len(solids),
        "closed_shells": len(solid.Shells()),
        "bbox": {"x": [bbox.xmin, bbox.xmax], "y": [bbox.ymin, bbox.ymax], "z": [bbox.zmin, bbox.zmax]},
        "volume": volume,
        "independent_volume": expected_volume,
        "volume_difference": volume - expected_volume,
        "witness_points_passed": len(samples),
        "coordinate_note": "x right, y back, z up; forward depth d=-y",
        "scale_note": "Proportional reconstruction of an undimensioned drawing; no physical dimensions inferred.",
        "parameters": asdict(p),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", "--step", dest="output", type=Path, help="Optional STEP output path (.step or .stp).")
    args = parser.parse_args(argv)
    if args.output and args.output.suffix.lower() not in {".step", ".stp"}:
        parser.error("--out must end in .step or .stp")
    try:
        model = build_model()
        report = validate_model(model)
        if args.output:
            if __package__:
                from .step_export import export_step
            else:
                from step_export import export_step
            exchange = export_step(model, args.output, backend="ocp", source_mode="proportional",
                                   assumptions=[f"原题未标尺寸；底座半径以{DEFAULT_PARAMETERS.base_radius:g} mm为名义尺度作比例重建，仅供学习。"])
            report["step_file"] = str(args.output.resolve())
            report["step_round_trip"] = exchange["status"]
    except (ImportError, ValueError, RuntimeError, OSError) as exc:
        if __package__:
            from .runtime_support import cli_error
        else:
            from runtime_support import cli_error
        parser.exit(2, cli_error(exc, "cad"))
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
