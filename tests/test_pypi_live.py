"""
Tests to make sure that req2flatpak stays compatible with the PyPI package index.

The tests run req2flatpak as a subprocess and query PyPI over the internet.
They are deliberately small to avoid putting too much load on PyPI.
"""

import json
import subprocess
import sys
import unittest
from pathlib import Path

from .markers import requires_pypi


@requires_pypi
class LivePypiTest(unittest.TestCase):
    """Run req2flatpak against the real PyPI."""

    def test_cli(self):
        """Install requests for one platform and check the build module."""
        result = subprocess.run(  # arguments are trusted test constants
            [
                sys.executable,
                "req2flatpak.py",
                "--requirements",
                "requests==2.28.1",
                "--target-platforms",
                "cp310-x86_64",
            ],
            cwd=Path(__file__).parent / "..",
            capture_output=True,
            check=True,
        )
        build_module = json.loads(result.stdout)
        self.assertIn("requests", build_module["build-commands"][0])
        self.assertTrue(build_module["sources"][0]["url"].endswith(".whl"))
