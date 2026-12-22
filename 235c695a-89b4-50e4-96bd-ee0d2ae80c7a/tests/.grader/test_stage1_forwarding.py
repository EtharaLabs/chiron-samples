"""Unit tests of the static build-forwarding check. Not copied into the verifier image.

Run from tests/.grader with: PYTHONDONTWRITEBYTECODE=1 python3 -m unittest test_stage1_forwarding
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from engine.stage1 import forwarding_static

DOCS_VARIABLE = """\
set(_docs_dir "${CMAKE_SOURCE_DIR}/docs")
add_custom_target(docs-gen COMMAND make -C "${_docs_dir}" gen USES_TERMINAL)
"""
DOCS_LITERAL = """\
add_custom_target(docs-gen COMMAND make -C "${CMAKE_SOURCE_DIR}/docs" gen)
"""
ROOT_VARIABLE = """\
set(_d "${CMAKE_SOURCE_DIR}")
add_custom_target(old-build COMMAND make -C "${_d}")
"""
MAKEFILE_FLAG = """\
set(_docs_dir "${CMAKE_SOURCE_DIR}/docs")
add_custom_target(old-build COMMAND make -C "${_docs_dir}" -f "${CMAKE_SOURCE_DIR}/Makefile")
"""
UNSET_VARIABLE = """\
add_custom_target(docs-gen COMMAND make -C "${_docs_dir}" gen)
"""


def forwarding(cmake: str) -> list[str]:
    with tempfile.TemporaryDirectory() as scratch:
        tree = Path(scratch)
        (tree / "cmake").mkdir()
        (tree / "cmake" / "YosysDocs.cmake").write_text(cmake, encoding="utf-8")
        return forwarding_static(tree, ["cmake/YosysDocs.cmake"])


class ForwardingStatic(unittest.TestCase):
    def test_docs_harness_passes_when_named_by_a_set_variable(self) -> None:
        self.assertEqual(forwarding(DOCS_VARIABLE), [])

    def test_docs_harness_passes_when_named_literally(self) -> None:
        self.assertEqual(forwarding(DOCS_LITERAL), [])

    def test_root_build_fails_when_named_by_a_set_variable(self) -> None:
        self.assertEqual(forwarding(ROOT_VARIABLE), ["cmake/YosysDocs.cmake: add_custom_target runs make"])

    def test_makefile_flag_fails_when_the_directory_is_the_harness(self) -> None:
        self.assertEqual(forwarding(MAKEFILE_FLAG), ["cmake/YosysDocs.cmake: add_custom_target runs make"])

    def test_directory_fails_when_its_variable_is_not_set_in_the_file(self) -> None:
        self.assertEqual(forwarding(UNSET_VARIABLE), ["cmake/YosysDocs.cmake: add_custom_target runs make"])


if __name__ == "__main__":
    unittest.main()
