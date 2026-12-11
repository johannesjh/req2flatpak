"""Automated tests for :class:req2flatpak.PlatformFactory."""

import json
import re
import tempfile
import unittest
from collections.abc import Iterable
from dataclasses import asdict, dataclass
from pathlib import Path

import req2flatpak
from req2flatpak import Platform, PlatformFactory


@dataclass
class RegressionTestData:
    """Represents a target platform (minor_version, architecture) and saved platform info."""

    minor_version: int
    architecture: str
    platforminfo_file: str | Path


class RegressionTest(unittest.TestCase):
    """Regression test to verify that req2flatpak's platform factory returns correct platform tags."""

    platform_pattern = r"^(?:py|cp)?(\d)(\d+)-(.*)$"
    filename_pattern = r"^(?:py|cp)?(\d)(\d+)-(.*)\.platforminfo.json$"

    @staticmethod
    def _load_platform_tags_from_file(filename: Path | str) -> list[str]:
        """Return the list of platform tags from a platforminfo .json file."""
        with open(filename, encoding="utf-8") as f:
            data = json.load(f)
        return data["python_tags"]

    @classmethod
    def _testdata(cls) -> Iterable[RegressionTestData]:
        """Yield testdata for subtests."""
        platforminfo_files = [
            entry
            for entry in Path(__file__).parent.iterdir()
            if entry.is_file() and re.match(cls.filename_pattern, entry.name)
        ]
        for file in platforminfo_files:
            # parse platform string from filename:
            platform_string_match = re.match(r"(.*)\.platforminfo\.json", file.name)
            if platform_string_match is None:
                raise ValueError(f"Unexpected platforminfo file name: {file.name}")
            platform_string = platform_string_match.group(1)

            # parse version and architecture from platform string:
            platform_string_match = re.match(cls.platform_pattern, platform_string)
            if platform_string_match is None:
                raise ValueError(f"Unexpected platform string: {platform_string}")
            major, minor, arch = platform_string_match.groups()
            if major != "3":
                raise ValueError(f"Unexpected python major version: {major}")
            yield RegressionTestData(
                minor_version=int(minor), architecture=arch, platforminfo_file=file
            )

    def test(self):
        """Runs the test case."""
        for data in self._testdata():
            with self.subTest(platforminfo=data.platforminfo_file):
                expected_tags = self._load_platform_tags_from_file(
                    data.platforminfo_file
                )
                generated_tags = PlatformFactory.from_python_version_and_arch(
                    minor_version=int(data.minor_version), arch=data.architecture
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

    def test_yaml(self):
        """Ensure that YAML files are read."""
        if not req2flatpak.yaml:
            self.skipTest("pyyaml is not installed")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "x.platforminfo.yaml"
            path.write_text(req2flatpak.yaml.dump(asdict(self.platform)))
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
