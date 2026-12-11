"""
End-to-end tests of req2flatpak.

Each test provides requirements as input and validates the build module as output.
This is tested in a test matrix that covers various scenarios
that are executed using both the CLI and Python API.

- Various scenarios:
  - a single requirement for a single platform.
  - a single requirement with platform-specific wheels for multiple platforms.
  - multiple requirements for multiple platforms.
  - a package without wheels, which is installed from its sdist.
- tested using both the CLI and Python API:
  - CLI with requirements as arguments or requirements file, with output as json or yaml.
  - API by calling req2flatpak's Python API.
"""

import json
import tempfile
import unittest
from abc import ABC
from collections.abc import Generator, Mapping, Sequence
from contextlib import contextmanager
from itertools import product
from typing import ClassVar
from unittest.mock import patch

from req2flatpak import (
    DownloadChooser,
    FlatpakGenerator,
    PlatformFactory,
    PypiClient,
    RequirementsParser,
)

from .markers import requires_yaml, yaml
from .test_cli import run_cli
from .test_docs_api import pypi_response


class Req2FlatpakBaseTest(ABC):
    """Base class for testing req2flatpak using both its CLI and API."""

    releases: ClassVar[Mapping[str, Sequence[str]]]
    """Requirement (``package==version``) -> file names that PyPI offers for it."""

    target_platforms: Sequence[str]
    """List of target platform names."""

    def validate_build_module(self, build_module: dict) -> None:
        """To be implemented by subclasses."""
        raise NotImplementedError

    @property
    def requirements(self) -> list[str]:
        """The requirements to be installed."""
        return list(self.releases)

    @contextmanager
    def offline_pypi(self) -> Generator[None, None, None]:
        """Replace PyPI by the made-up responses of ``releases``."""
        cache = {}
        for requirement, filenames in self.releases.items():
            package, version = requirement.split("==")
            url = f"https://pypi.org/pypi/{package}/{version}/json"
            cache[url] = pypi_response(filenames)
        with patch.object(PypiClient, "cache", cache):
            yield

    def run_cli(self, *args: str) -> str:
        """Run req2flatpak's cli offline and return its stdout."""
        with self.offline_pypi():
            code, stdout, stderr = run_cli(
                *args, "--target-platforms", *self.target_platforms
            )
        assert code == 0, stderr  # noqa: S101
        return stdout

    def test_cli_with_reqs_as_args(self):
        """Runs req2flatpak by passing requirements as commandline arguments."""
        stdout = self.run_cli("--requirements", *self.requirements)
        self.validate_build_module(json.loads(stdout))

    @requires_yaml
    def test_cli_with_reqs_as_args_yaml(self):
        """Runs req2flatpak by passing requirements as cmdline arg, using yaml as output format."""
        stdout = self.run_cli("--requirements", *self.requirements, "--yaml")
        self.validate_build_module(yaml.safe_load(stdout))

    def test_cli_with_reqs_as_file(self):
        """Runs req2flatpak by passing requirements as requirements.txt file."""
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8") as req_file:
            req_file.write("\n".join(self.requirements))
            req_file.flush()
            stdout = self.run_cli("--requirements-file", req_file.name)
        self.validate_build_module(json.loads(stdout))

    @requires_yaml
    def test_cli_with_reqs_as_file_yaml(self):
        """Runs req2flatpak by passing requirements as a file, using yaml as output format."""
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8") as req_file:
            req_file.write("\n".join(self.requirements))
            req_file.flush()
            stdout = self.run_cli("--requirements-file", req_file.name, "--yaml")
        self.validate_build_module(yaml.safe_load(stdout))

    def test_api(self):
        """Runs req2flatpak by calling its python api."""
        platforms = []
        for platform_string in self.target_platforms:
            platform = PlatformFactory.from_string(platform_string)
            if platform is None:
                raise AssertionError(f"Invalid target platform: {platform_string}")
            platforms.append(platform)
        requirements = RequirementsParser.parse_string("\n".join(self.requirements))
        with self.offline_pypi():
            releases = PypiClient.get_releases(requirements)
        downloads = set()
        for release in releases:
            for platform in platforms:
                download = DownloadChooser.wheel_or_sdist(release, platform)
                if download is None:
                    raise AssertionError(f"No download found for {release.package}")
                downloads.add(download)
        build_module = FlatpakGenerator.build_module(requirements, downloads)
        self.validate_build_module(build_module)


class SinglePlatformTest(Req2FlatpakBaseTest, unittest.TestCase):
    """Test involving a single requirement and a single target platform."""

    releases: ClassVar[Mapping[str, Sequence[str]]] = {
        "requests==2.28.1": [
            "requests-2.28.1-py3-none-any.whl",
            "requests-2.28.1.tar.gz",
        ]
    }
    target_platforms = ("cp310-x86_64",)

    def validate_build_module(self, build_module):
        """Validate that the build module installs requests."""
        self.assertIn("requests", build_module["build-commands"][0])
        self.assertIn("requests", build_module["sources"][0]["url"])


class MultiPlatformTest(Req2FlatpakBaseTest, unittest.TestCase):
    """Test involving a single requirement with platform-specific wheels."""

    releases: ClassVar[Mapping[str, Sequence[str]]] = {
        "scikit-learn==1.1.3": [
            "scikit_learn-1.1.3-cp310-cp310-manylinux_2_17_x86_64.manylinux2014_x86_64.whl",
            "scikit_learn-1.1.3-cp310-cp310-manylinux_2_17_aarch64.manylinux2014_aarch64.whl",
            "scikit-learn-1.1.3.tar.gz",
        ]
    }
    target_platforms = ("cp310-x86_64", "cp310-aarch64")

    def validate_build_module(self, build_module):
        """Validate that the build module installs scikit-learn."""
        self.assertIn("scikit-learn", build_module["build-commands"][0])
        self.assertTrue(build_module["sources"])

        # each url must contain scikit-learn:
        for source in build_module["sources"]:
            self.assertIn("scikit_learn", source["url"])

        # each architecture must be found in the urls:
        for arch in ["x86_64", "aarch64"]:
            self.assertTrue(
                any(arch in source["url"] for source in build_module["sources"]),
                f"The architecture {arch} was not found in the build module's sources.",
            )


class MultiReqTest(Req2FlatpakBaseTest, unittest.TestCase):
    """Test involving multiple requirements for multiple target platforms."""

    releases: ClassVar[Mapping[str, Sequence[str]]] = {
        "numpy==1.23.4": [
            "numpy-1.23.4-cp310-cp310-manylinux_2_17_x86_64.manylinux2014_x86_64.whl",
            "numpy-1.23.4-cp310-cp310-manylinux_2_17_aarch64.manylinux2014_aarch64.whl",
        ],
        "pandas==1.5.1": [
            "pandas-1.5.1-cp310-cp310-manylinux_2_17_x86_64.manylinux2014_x86_64.whl",
            "pandas-1.5.1-cp310-cp310-manylinux_2_17_aarch64.manylinux2014_aarch64.whl",
        ],
    }
    target_platforms = ("cp310-x86_64", "cp310-aarch64")

    def validate_build_module(self, build_module):
        """Validate that the build module installs the required packages."""
        packages = [r.split("==")[0].strip() for r in self.requirements]
        architectures = [a.split("-")[1] for a in self.target_platforms]

        # each package must be found in the build command:
        for package in packages:
            self.assertIn(package, build_module["build-commands"][0])

        # each package and architecture must be found in the urls:
        for package, arch in product(packages, architectures):
            self.assertTrue(
                any(
                    package in source["url"] and arch in source["url"]
                    for source in build_module["sources"]
                ),
                f"The package {package} and architecture {arch} was not found in the build module's sources.",
            )


class SdistOnlyTest(Req2FlatpakBaseTest, unittest.TestCase):
    """Test involving a package without wheels, which is installed from its sdist."""

    releases: ClassVar[Mapping[str, Sequence[str]]] = {
        "beancount==2.3.5": ["beancount-2.3.5.tar.gz"]
    }
    target_platforms = ("cp310-x86_64", "cp310-aarch64")

    def validate_build_module(self, build_module):
        """Validate that the build module installs beancount from its sdist."""
        self.assertIn("beancount", build_module["build-commands"][0])
        self.assertEqual(len(build_module["sources"]), 1)
        self.assertTrue(build_module["sources"][0]["url"].endswith(".tar.gz"))
