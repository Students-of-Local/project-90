"""Every syntax node must be visited, once per occurrence, in standard walk order."""
import ast
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from p90 import security  # noqa: E402


class ScanCost(unittest.TestCase):
    def test_depth_check_does_not_repeat_the_full_tree_walk(self):
        code = "class Square:\n    def area(self, x):\n        return x * x\n" * 50
        expected = list(ast.walk(ast.parse(code)))
        visits = []
        children = ast.iter_child_nodes

        def record(node):
            visits.append(type(node))
            return children(node)

        findings = []
        with patch.object(ast, "iter_child_nodes", record):
            security._scan_python_ast(code, "square.py", findings)
        self.assertEqual(findings, [])
        self.assertEqual(len(visits), len(expected))
        self.assertEqual(visits, list(map(type, expected)))

    def test_depth_limit_includes_root_and_deepest_node(self):
        tree = ast.parse("z = (x + y) * (a - b)")
        expected = list(ast.walk(tree))
        self.assertEqual(security._bounded_walk(tree, 6), expected)
        self.assertIsNone(security._bounded_walk(tree, 5))
        self.assertIsNone(security._bounded_walk(tree, 0))

    def test_unicode_line_order_is_preserved_across_ascii_lines(self):
        findings = []
        text = "\ufefftitle\nAlpha\nBeta\nça\n\ufeffnote\nGamma\n\ufeff"
        security._scan_invisible_unicode(text, "notes.md", findings)
        self.assertEqual([item.line for item in findings], [5, 7])


if __name__ == "__main__":
    unittest.main()
