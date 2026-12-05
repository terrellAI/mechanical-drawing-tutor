"""Small, standard-library-only geometry helpers for orthographic tutoring.

World axes: x right, y back, z up. Page axes: x right, y down.
These helpers neither infer a solid from photographs nor solve general visibility.
All malformed, nonfinite, unsupported or numerically degenerate inputs raise
ValueError. Coordinates and lengths use one consistent unit.
"""

# BEGIN OFFLINE COURSE SOURCE
if __package__:
    from .release_support import source_path as _course_source_path
else:
    from release_support import source_path as _course_source_path
__file__ = _course_source_path(__file__)
# END OFFLINE COURSE SOURCE

from collections.abc import Sequence
from math import isfinite, sqrt
from numbers import Real


_MARGIN = 1e-10
_RESIDUAL_TOL = 5e-9


def _number(value, name):
    if isinstance(value, bool) or not isinstance(value, Real):
        raise ValueError(f"{name} must be a finite real number")
    try:
        result = float(value)
    except (OverflowError, ValueError):
        raise ValueError(f"{name} must be a finite real number") from None
    if not isfinite(result):
        raise ValueError(f"{name} must be a finite real number")
    return result


def _vector(value, length, name):
    if (isinstance(value, (str, bytes, bytearray))
            or not isinstance(value, Sequence) or len(value) != length):
        raise ValueError(f"{name} must be a sequence of {length} finite real numbers")
    return tuple(_number(item, f"{name}[{index}]")
                 for index, item in enumerate(value))


def _positive(value, name):
    result = _number(value, name)
    if result <= 0:
        raise ValueError(f"{name} must be positive")
    return result


def project_point(point, view, origin=(0, 0), scale=1):
    """Return a two-coordinate page projection of one finite 3D point.

    view is exactly 'front', 'top', 'left' or 'right'. origin is the page
    location of the world origin. scale must be positive. Origins are used
    as supplied: choose equal front/top origin x values and equal front/side
    origin y values when the drawing must align those views.
    """
    if not isinstance(view, str) or view not in ("front", "top", "left", "right"):
        raise ValueError("view must be front, top, left or right")
    x, y, z = _vector(point, 3, "point")
    ox, oy = _vector(origin, 2, "origin")
    factor = _positive(scale, "scale")
    if view == "front":
        result = (ox + factor*x, oy - factor*z)
    elif view == "top":
        result = (ox + factor*x, oy - factor*y)
    elif view == "left":
        result = (ox - factor*y, oy - factor*z)
    else:
        result = (ox + factor*y, oy - factor*z)
    if not all(isfinite(item) for item in result):
        raise ValueError("projection overflows; rescale the coordinates or drawing")
    return result


def miter_route(point, top_origin, side_origin, scale=1, side="left"):
    """Return (top_screen, turn_screen, side_screen) for a 45-degree transfer.

    Both views use the same positive scale. The route runs horizontally from
    top_screen to turn_screen=(side_screen.x, top_screen.y), then vertically.
    For left views the miter has slope +1 and y-x=top_oy-side_ox; for right
    views it has slope -1 and y+x=top_oy+side_ox. This transfers depth only;
    use a correctly aligned front view to determine height. No origin is
    adjusted automatically, and no first/third-angle layout is inferred.
    """
    if not isinstance(side, str) or side not in ("left", "right"):
        raise ValueError("side must be left or right")
    top_screen = project_point(point, "top", top_origin, scale)
    side_screen = project_point(point, side, side_origin, scale)
    turn_screen = (side_screen[0], top_screen[1])
    return top_screen, turn_screen, side_screen


def semicylinder_d_intersection(R, r, depth):
    """Return the positive (x,z) branch for one specific pair of surfaces.

    The horizontal upper semicylinder is y**2+z**2=R**2, z>=0.
    The curved right half of the upright D-section is x**2+y**2=r**2,
    x>=0. depth is world y. Require R>r>0 and abs(depth)<=r.
    Thus x=sqrt(r**2-depth**2), z=sqrt(R**2-depth**2). Flat D faces and
    finite solid extents are not included; this is not a general intersection
    or visibility solver. Endpoint depths +/-r are valid.
    """
    large = _positive(R, "R")
    small = _positive(r, "r")
    y = _number(depth, "depth")
    if large <= small or abs(y) > small:
        raise ValueError("this model requires R > r > 0 and abs(depth) <= r")

    def positive_root(radius):
        ratio = abs(y) / radius
        # Factoring after normalization avoids overflow in radius**2.
        return radius * sqrt((1 - ratio) * (1 + ratio))

    return positive_root(small), positive_root(large)


def cut_pyramid(a, H, h, b, k):
    """Return named 3D points for a depth-through notch in a diamond pyramid.

    Original solid: abs(x)+abs(y)<=a*(1-z/H), 0<=z<=H.
    Remove h<z<b-k*x. Supported topology requires 0<h<b<H, k>0 and
    0<q=(b-h)/k<r_h=a*(1-h/H). All parameters must be finite, a and H
    positive. A lies on the left original ridge; E points lie on front/back
    ridges; B points are the two endpoints shared by both cutting faces;
    C and D lie on the horizontal cut. Names ending '_front' have y<0,
    and '_back' have y>0. Base vertices and the two center points are included.

    To avoid nearly merged vertices, relevant normalized height/depth gaps
    must exceed 1e-10. Other topologies or unstable scales raise ValueError.
    The returned dict contains coordinates only, not preclassified line types.
    """
    a = _positive(a, "a")
    H = _positive(H, "H")
    h = _number(h, "h")
    b = _number(b, "b")
    k = _positive(k, "k")
    if not 0 < h < b < H:
        raise ValueError("this notch topology requires 0 < h < b < H")
    q = (b - h) / k
    r_h = a * (1 - h/H)
    r_b = a * (1 - b/H)
    t = k * (a/H)
    if not all(isfinite(value) for value in (q, r_h, r_b, t)):
        raise ValueError("numerically unstable parameters; rescale the model")
    if not 0 < q < r_h:
        raise ValueError("this notch topology requires 0 < (b-h)/k < a*(1-h/H)")

    # d_A is the normalized distance of A below the apex.
    d_A = (1 - b/H) / (1 + t)
    a_above_b = (1 - b/H) * (t / (1 + t))
    margins = (h/H, (b-h)/H, (H-b)/H, q/a, (r_h-q)/a, d_A, a_above_b)
    if min(margins) <= _MARGIN:
        raise ValueError("degenerate or numerically critical notch parameters")
    x_A = -a * d_A
    z_A = H * (1 - d_A)
    w = r_h - q
    points = {
        "S": (0.0, 0.0, H), "A": (x_A, 0.0, z_A),
        "C": (-r_h, 0.0, h),
        "E_back": (0.0, r_b, b), "E_front": (0.0, -r_b, b),
        "B_back": (q, w, h), "B_front": (q, -w, h),
        "D_back": (0.0, r_h, h), "D_front": (0.0, -r_h, h),
        "base_left": (-a, 0.0, 0.0), "base_right": (a, 0.0, 0.0),
        "base_back": (0.0, a, 0.0), "base_front": (0.0, -a, 0.0),
        "base_center": (0.0, 0.0, 0.0), "cut_center": (0.0, 0.0, h),
    }
    _verify_cut_points(points, a, H, h, b, t)
    return points


def _verify_cut_points(points, a, height, h, b, slope_ratio):
    """Check normalized incidence residuals before returning a usable model."""
    slant = {"A", "E_back", "E_front", "B_back", "B_front"}
    horizontal = {"C", "D_back", "D_front", "B_back", "B_front", "cut_center"}
    centers = {"base_center", "cut_center"}
    for name, point in points.items():
        if not all(isfinite(value) for value in point):
            raise ValueError("computed a nonfinite pyramid point")
        x, y, z = point
        xn, yn, zn = x/a, y/a, z/height
        boundary = abs(xn) + abs(yn) + zn
        invalid = not (0 <= zn <= 1) or boundary > 1 + _RESIDUAL_TOL
        if name not in centers:
            invalid |= abs(boundary - 1) > _RESIDUAL_TOL
        if name in slant:
            invalid |= abs(zn + slope_ratio*xn - b/height) > _RESIDUAL_TOL
        if name in horizontal:
            invalid |= abs(zn - h/height) > _RESIDUAL_TOL
        if invalid:
            raise ValueError(f"unstable edge/plane incidence at {name}; rescale the model")
