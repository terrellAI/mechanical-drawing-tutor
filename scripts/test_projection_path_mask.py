"""Geometric regression tests for removing only the supplied answer curves."""

import copy
import math
import unittest

try:
    from projection_path_mask import mask_projected_paths, select_projected_paths
except ModuleNotFoundError as error:
    if error.name != "projection_path_mask":
        raise
    mask_projected_paths = None
    select_projected_paths = None


def circle(radius, start, end, segments, center=(0, 0)):
    return [[center[0]+radius*math.cos(start+(end-start)*i/segments),
             center[1]+radius*math.sin(start+(end-start)*i/segments)]
            for i in range(segments+1)]


def ellipse(start, end, segments, center=(21, -13), rotation=.43):
    c, s = math.cos(rotation), math.sin(rotation)
    return [[center[0]+12*c*math.cos(t)-5*s*math.sin(t),
             center[1]+12*s*math.cos(t)+5*c*math.sin(t)]
            for t in [start+(end-start)*i/segments for i in range(segments+1)]]


def total_length(paths):
    return sum(math.dist(a, b) for path in paths for a, b in zip(path, path[1:]))


class ProjectedPathMaskTests(unittest.TestCase):
    def mask(self, paths, masks, tolerance=.12):
        self.assertTrue(callable(mask_projected_paths), "projection_path_mask is not implemented")
        return mask_projected_paths(paths, masks, tolerance)

    def assertPathsAlmostEqual(self, actual, expected, tolerance=1e-8):
        self.assertEqual([len(p) for p in actual], [len(p) for p in expected])
        for a, b in zip(actual, expected):
            for p, q in zip(a, b):
                self.assertLessEqual(math.dist(p, q), tolerance)

    def test_full_coincidence_in_both_directions(self):
        path = [[-3, 2], [7, 2]]
        for mask in (path, path[::-1], [[-9, 2], [12, 2]]):
            with self.subTest(mask=mask):
                self.assertEqual(self.mask([path], [mask]), [])

    def test_partial_overlap_clips_exactly_at_mask_endpoints(self):
        self.assertPathsAlmostEqual(self.mask([[[0, 0], [10, 0]]], [[[3, 0], [7, 0]]]),
                                    [[[0, 0], [3, 0]], [[7, 0], [10, 0]]])
        self.assertPathsAlmostEqual(self.mask([[[0, 0], [10, 0]]], [[[-4, 0], [3, 0]]]),
                                    [[[3, 0], [10, 0]]])

    def test_oblique_local_overlap_preserves_exact_geometry(self):
        self.assertPathsAlmostEqual(self.mask([[[1, -2], [13, 14]]], [[[10, 10], [4, 2]]]),
                                    [[[1, -2], [4, 2]], [[10, 10], [13, 14]]])

    def test_union_of_many_segments_and_masks_has_no_spurious_gaps(self):
        path = [[0, 0], [3, 0], [6, 0], [10, 0]]
        masks = [[[2, 0], [4, 0]], [[8, 0], [5, 0]], [[4, 0], [5, 0]]]
        self.assertPathsAlmostEqual(self.mask([path], masks), [[[0, 0], [2, 0]], [[8, 0], [10, 0]]])

    def test_disjoint_masks_preserve_the_intervening_known_edge(self):
        self.assertPathsAlmostEqual(self.mask([[[0, 0], [10, 0]]],
                                             [[[1, 0], [2, 0]], [[7, 0], [8, 0]]]),
                                    [[[0, 0], [1, 0]], [[2, 0], [7, 0]], [[8, 0], [10, 0]]])

    def test_transverse_and_shallow_crossings_make_no_gap(self):
        paths = [[[0, 0], [10, 0]]]
        for mask in ([[5, -2], [5, 2]], [[-1, -.03], [11, .03]], [[10, 0], [12, 3]]):
            with self.subTest(mask=mask):
                self.assertEqual(self.mask(paths, [mask]), paths)

    def test_nearby_parallel_independent_edge_is_preserved_inside_tolerance(self):
        paths = [[[0, .025], [10, .025]]]
        self.assertEqual(self.mask(paths, [[[0, 0], [10, 0]]]), paths)

    def test_different_circle_sampling_is_removed(self):
        self.assertEqual(self.mask([circle(10, -.2, 1.8, 27)],
                                   [circle(10, -.2, 1.8, 43)]), [])

    def test_rotated_ellipse_with_reversed_sampling_is_removed(self):
        self.assertEqual(self.mask([ellipse(-.4, 2.1, 32)],
                                   [ellipse(2.1, -.4, 53)]), [])

    def test_closed_circle_with_different_start_and_sampling_is_removed(self):
        self.assertEqual(self.mask([circle(10, 0, 2*math.pi, 72)],
                                   [circle(10, .037, 2*math.pi+.037, 97)]), [])

    def test_partial_arc_removes_only_its_angular_range(self):
        path = circle(10, -.2, 1.8, 41)
        kept = self.mask([path], [circle(10, .3, 1.1, 29)])
        self.assertEqual(len(kept), 2)
        self.assertLess(math.dist(kept[0][0], path[0]), 1e-9)
        self.assertLess(math.dist(kept[1][-1], path[-1]), 1e-9)
        self.assertAlmostEqual(math.atan2(kept[0][-1][1], kept[0][-1][0]), .3, delta=.002)
        self.assertAlmostEqual(math.atan2(kept[1][0][1], kept[1][0][0]), 1.1, delta=.002)
        self.assertAlmostEqual(total_length(kept), 12, delta=.02)

    def test_select_and_mask_share_cut_points_and_partition_length(self):
        self.assertTrue(callable(select_projected_paths))
        examples = [([[[0, 0], [10, 0]]], [[[3, 0], [7, 0]]]),
                    ([circle(10, -.2, 1.8, 41)], [circle(10, .3, 1.1, 29)])]
        for paths, masks in examples:
            with self.subTest(curve=len(paths[0]) > 2):
                kept = self.mask(paths, masks)
                selected = select_projected_paths(paths, masks)
                self.assertEqual(len(selected), 1)
                self.assertEqual(kept[0][-1], selected[0][0])
                self.assertEqual(selected[-1][-1], kept[-1][0])
                self.assertAlmostEqual(total_length(kept)+total_length(selected),
                                       total_length(paths), delta=1e-10)
                self.assertEqual(select_projected_paths(paths, []), [])

    def test_parabola_and_hyperbola_sampling_match_only_same_branch(self):
        def parabola(start, end, count):
            return [[x, .4*x*x+1] for x in [start+(end-start)*i/count for i in range(count+1)]]
        path = parabola(-3, 4, 71)
        selected = select_projected_paths([path], [parabola(-1.2, .7, 25)])
        self.assertEqual(len(selected), 1)
        self.assertAlmostEqual(selected[0][0][0], -1.2, delta=.003)
        self.assertAlmostEqual(selected[0][-1][0], .7, delta=.003)
        def hyperbola(start, end, count, sign=1):
            return [[sign*4*math.cosh(t), 2*math.sinh(t)]
                    for t in [start+(end-start)*i/count for i in range(count+1)]]
        path = hyperbola(-1.2, 1.2, 37)
        self.assertEqual(self.mask([path], [hyperbola(1.2, -1.2, 52)]), [])
        self.assertEqual(self.mask([path], [hyperbola(-1.2, 1.2, 52, -1)]), [path])

    def test_offset_conic_and_crossing_conic_are_not_the_same_curve(self):
        path = circle(10, 0, 2*math.pi, 72)
        for mask in (circle(10.025, 0, 2*math.pi, 97),
                     circle(10, 0, 2*math.pi, 97, center=(.025, 0)),
                     circle(10, 0, 2*math.pi, 97, center=(5, 0))):
            with self.subTest(first=mask[0]):
                self.assertEqual(self.mask([path], [mask]), [path])

    def test_coarse_polygon_is_not_misidentified_as_a_sampled_circle(self):
        polygon = circle(10, 0, 2*math.pi, 4)
        self.assertEqual(self.mask([polygon], [circle(10, 0, 2*math.pi, 96)]), [polygon])

    def test_shared_anchor_general_curve_can_use_declared_deflection(self):
        def quartic(count):
            return [[x, .05*x**4+.2*x] for x in [-2+4*i/count for i in range(count+1)]]
        self.assertEqual(self.mask([quartic(24)], [quartic(37)]), [])

    def test_closed_general_curve_shared_anchor_can_be_inside_mask_cycle(self):
        def loop(start, count):
            angles = [start+2*math.pi*i/count for i in range(count+1)]
            return [[(10+2*math.cos(3*t))*math.cos(t),
                     (10+2*math.cos(3*t))*math.sin(t)] for t in angles]
        # The first path point is mask vertex 24, not the mask's seam.
        self.assertEqual(self.mask([loop(math.pi/2, 71)], [loop(0, 96)]), [])
        self.assertEqual(self.mask([loop(math.pi/2, 71)[::-1]], [loop(0, 96)]), [])

    def test_small_cad_kernel_errors_do_not_break_shared_curve_identity(self):
        source = circle(10, 0, 1.5, 27)
        for i, point in enumerate(source):
            angle = 1.5*i/27
            perturbation = 6e-8*math.sin(3*angle)
            point[0] += perturbation*math.cos(angle)
            point[1] += perturbation*math.sin(angle)
        self.assertEqual(self.mask([source], [circle(10, 0, 1.5, 43)]), [])
        unrelated = circle(10.00001, 0, 1.5, 43)
        original = circle(10, 0, 1.5, 27)
        self.assertEqual(self.mask([original], [unrelated]), [original])

    def test_same_polyline_corner_and_multiple_input_paths(self):
        path = [[0, 0], [4, 0], [4, 3]]
        separate = [[20, 0], [25, 0]]
        self.assertEqual(self.mask([path, separate], [path[::-1]]), [separate])

    def test_tolerance_zero_performs_exact_segment_overlap_only(self):
        path = circle(10, 0, 1, 13)
        self.assertEqual(self.mask([path], [circle(10, 0, 1, 21)], tolerance=0), [path])
        self.assertEqual(self.mask([[[0, 0], [10, 0]]], [[[0, 0], [10, 0]]], tolerance=0), [])

    def test_empty_and_zero_length_inputs_are_ignored_without_zero_length_output(self):
        self.assertEqual(self.mask([], []), [])
        self.assertEqual(self.mask([[], [[1, 2]], [[3, 4], [3, 4]]], []), [])
        self.assertEqual(self.mask([[[0, 0], [0, 0], [2, 0]]],
                                   [[], [[1, 0], [1, 0]]]), [[[0, 0], [2, 0]]])

    def test_reject_nonfinite_and_malformed_points_and_tolerances(self):
        good = [[[0, 0], [1, 0]]]
        for bad in (math.nan, math.inf, -math.inf, -.01, True, "wide"):
            with self.subTest(tolerance=bad), self.assertRaises((ValueError, TypeError)):
                self.mask(good, [], bad)
        for bad in ([[[0, 0], [math.inf, 1]]], [[[0, 0, 0], [1, 2, 3]]], [[None]], None):
            with self.subTest(paths=bad), self.assertRaises((ValueError, TypeError)):
                self.mask(bad, [])
            with self.subTest(masks=bad), self.assertRaises((ValueError, TypeError)):
                self.mask(good, bad)

    def test_inputs_are_not_mutated_and_outputs_are_fresh(self):
        paths = [[[0, 0], [10, 0]], [[0, 2], [10, 2]]]
        masks = [[[3, 0], [7, 0]]]
        before = copy.deepcopy((paths, masks))
        result = self.mask(paths, masks)
        self.assertEqual((paths, masks), before)
        result[-1][0][0] = 999
        self.assertEqual((paths, masks), before)

    def test_unrelated_bounding_boxes_do_not_remove_any_edge(self):
        paths = [[[0, 0], [10, 0]], [[0, 3], [10, 3]]]
        masks = [[[1, -1], [9, 1], [1, 4], [9, -2]]]
        self.assertEqual(self.mask(paths, masks), paths)


if __name__ == "__main__":
    unittest.main()
