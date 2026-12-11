"""Automated tests for :class:req2flatpak.PlatformFactory."""

import json
import re
import tempfile
import unittest
from dataclasses import asdict
from pathlib import Path

from req2flatpak import Platform, PlatformFactory

from .markers import requires_yaml, yaml


class RegressionTest(unittest.TestCase):
    """Regression test to verify that req2flatpak's platform factory keeps guessing the same platform tags."""

    def test(self):
        """Compare generated tags with each saved ``<py|cp>3<minor>-<arch>.platforminfo.json``."""
        pattern = re.compile(r"^(?:py|cp)?3(\d+)-(.+)\.platforminfo\.json$")
        for file in sorted(Path(__file__).parent.glob("*.platforminfo.json")):
            match = pattern.match(file.name)
            if match is None:
                continue
            minor_version, arch = match.groups()
            with self.subTest(platforminfo=file.name):
                expected_tags = json.loads(file.read_text(encoding="utf-8"))[
                    "python_tags"
                ]
                generated_tags = PlatformFactory.from_python_version_and_arch(
                    minor_version=int(minor_version), arch=arch
                ).python_tags
                self.assertEqual(expected_tags, generated_tags)


class FromStringTest(unittest.TestCase):
    """Tests for :meth:`PlatformFactory.from_string`."""

    def test_valid_platform_string(self):
        """Ensure that a platform string gives the python version and tags of that platform."""
        platform = PlatformFactory.from_string("cp314-x86_64")
        if platform is None:
            self.fail("No platform was created.")
        self.assertEqual(platform.python_version, ["3", "14"])
        self.assertTrue(platform.python_tags)
        self.assertTrue(all("aarch64" not in tag for tag in platform.python_tags))

    def test_quoted_platforms_are_not_valid(self):
        """Ensure that several platforms in one string are rejected (issue #84)."""
        with self.assertRaises(ValueError):
            PlatformFactory.from_string("cp314-x86_64 cp314-aarch64")


class FromFileTest(unittest.TestCase):
    """Tests for reading platform info files."""

    platform = Platform(
        python_version=["3", "14", "9"],
        python_tags=["cp314-cp314-manylinux_2_44_x86_64", "py3-none-any"],
        arch="x86_64",
        glibc_version="2.44",
        runtime="org.gnome.Platform//51",
        installed_packages={"jinja2": "3.1.6"},
    )

    def test_json(self):
        """Ensure that JSON files are read."""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "x.platforminfo.json"
            path.write_text(json.dumps(asdict(self.platform)))
            self.assertEqual(PlatformFactory.from_file(path), self.platform)

    @requires_yaml
    def test_yaml(self):
        """Ensure that YAML files are read."""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "x.platforminfo.yaml"
            path.write_text(yaml.dump(asdict(self.platform)))
            self.assertEqual(PlatformFactory.from_file(path), self.platform)


class ManylinuxMaxTest(unittest.TestCase):
    """Tests for the ``manylinux_max`` parameter (issue #63)."""

    def test_default_is_35(self):
        """
        Ensure that the default stays at glibc 2.35.

        Note that 2.35 is just a current default that is subject to change over time.
        """
        default = PlatformFactory.from_python_version_and_arch(minor_version=14)
        explicit = PlatformFactory.from_python_version_and_arch(
            minor_version=14, manylinux_max=35
        )
        self.assertEqual(default, explicit)
        self.assertIn("cp314-cp314-manylinux_2_35_x86_64", default.python_tags)
        self.assertNotIn("cp314-cp314-manylinux_2_36_x86_64", default.python_tags)

    def test_larger_value_adds_newer_tags(self):
        """Ensure that manylinux_2_44 down to manylinux_2_36 are added in order."""
        default = PlatformFactory.from_python_version_and_arch(minor_version=14)
        newer = PlatformFactory.from_python_version_and_arch(
            minor_version=14, manylinux_max=44
        )
        tags = newer.python_tags
        expected = [f"cp314-cp314-manylinux_2_{v}_x86_64" for v in range(44, 17, -1)]
        self.assertEqual(tags[: len(expected)], expected)
        self.assertEqual(len(tags), len(set(tags)))
        self.assertEqual(
            [t for t in tags if not re.search(r"manylinux_2_(3[6-9]|4\d)_", t)],
            default.python_tags,
        )

    def test_value_below_17_is_rejected(self):
        """Ensure that unsupported values raise ValueError."""
        with self.assertRaises(ValueError):
            PlatformFactory.from_python_version_and_arch(
                minor_version=14, manylinux_max=16
            )

    def test_no_none_in_tags(self):
        """Ensure that duplicates are skipped instead of yielded as None."""
        for minor_version in (1, 2, 14):
            tags = list(
                PlatformFactory._cp3_linux_tags(
                    minor_version=minor_version, manylinux_max=40
                )
            )
            self.assertNotIn(None, tags)
            self.assertEqual(len(tags), len(set(tags)))


if __name__ == "__main__":
    unittest.main(verbosity=2)
