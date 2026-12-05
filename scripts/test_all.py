"""Let standard unittest discovery enumerate the complete compact distribution."""
from pathlib import Path
import unittest
import sys


def load_tests(loader, tests, pattern):
    root = Path(__file__).resolve().parents[1]
    if not (root / 'assets/offline/release.json').is_file():
        # In an authored or restored tree the tests are already individually visible.
        return tests
    from release_support import original_tree
    scripts = original_tree(root) / 'scripts'
    # unittest checks module origins during discovery. The restored tree also has
    # this entry, and must resolve its own copy when standard discovery visits it.
    entry = sys.modules.pop(__name__)
    try:
        nested_loader = unittest.TestLoader()
        nested_loader.testNamePatterns = loader.testNamePatterns
        return nested_loader.discover(str(scripts), pattern or 'test*.py')
    finally:
        sys.modules[__name__] = entry
