"""Tests that query the live PyPI and run req2flatpak as a subprocess."""

import json
import subprocess
import tempfile
import unittest
from abc import ABC
from collections.abc import Generator, Sequence
from contextlib import contextmanager
from itertools import product
from pathlib import Path

from req2flatpak import (
    DownloadChooser,
    FlatpakGenerator,
    PlatformFactory,
    PypiClient,
    RequirementsParser,
)

from .markers import requires_pypi, requires_yaml, yaml


class Req2FlatpakBaseTest(ABC):
    """Base class for testing req2flatpak using both its CLI and API."""

    requirements: Sequence[str]

    target_platforms: Sequence[str]

    def validate_build_module(self, build_module: dict) -> None:
        """To be implemented by subclasses."""
        raise NotImplementedError

    @contextmanager
    def requirements_file(
        self,
    ) -> Generator[tempfile._TemporaryFileWrapper, None, None]:
        """Create a temporary requirements file."""
        with tempfile.NamedTemporaryFile(mode="w+", encoding="utf-8") as req_file:
            req_file.write("\n".join(self.requirements))
            req_file.flush()
            req_file.seek(0)
            yield req_file

    def _run_r2f(self, args: list[str]) -> subprocess.CompletedProcess:
        """Run req2flatpak's cli in a subprocess."""
        cwd = Path(__file__).parent / ".."
        cmd = ["python3", "req2flatpak.py"]
        return subprocess.run(  # noqa: S603  # arguments are trusted test constants
            cmd + args, cwd=cwd, capture_output=True, check=True
        )

    def test_cli_with_reqs_as_args(self):
        """Runs req2flatpak by passing requirements as commandline arguments."""
        args = ["--requirements", *self.requirements]
        args += ["--target-platforms", *self.target_platforms]
        result = self._run_r2f(args)
        build_module = json.loads(result.stdout)
        self.validate_build_module(build_module)

    @requires_yaml
    def test_cli_with_reqs_as_args_yaml(self):
        """Runs req2flatpak in yaml mode by passing requirements as cmdline arg."""
        args = ["--requirements", *self.requirements]
        args += ["--target-platforms", *self.target_platforms]
        args += ["--yaml"]
        result = self._run_r2f(args)
        build_module = yaml.safe_load(result.stdout)
        self.validate_build_module(build_module)

    def test_cli_with_reqs_as_file(self):
        """Runs req2flatpak by passing requirements as requirements.txt file."""
        with self.requirements_file() as req_file:
            args = ["--requirements-file", req_file.name]
            args += ["--target-platforms", *self.target_platforms]
            result = self._run_r2f(args)
            build_module = json.loads(result.stdout)
            self.validate_build_module(build_module)

    @requires_yaml
    def test_cli_with_reqs_as_file_yaml(self):
        """Runs req2flatpak by passing requirements as requirements.txt file."""
        with self.requirements_file() as req_file:
            args = ["--requirements-file", req_file.name]
            args += ["--target-platforms", *self.target_platforms]
            args += ["--yaml"]
            result = self._run_r2f(args)
            build_module = yaml.safe_load(result.stdout)
            self.validate_build_module(build_module)

    def test_api(self):
        """Runs req2flatpak by calling its python api."""
        platforms = []
        for platform_string in self.target_platforms:
            platform = PlatformFactory.from_string(platform_string)
            if platform is None:
                raise AssertionError(f"Invalid target platform: {platform_string}")
            platforms.append(platform)
        requirements = RequirementsParser.parse_string("\n".join(self.requirements))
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


@requires_pypi
class SinglePlatformTest(unittest.TestCase, Req2FlatpakBaseTest):
    """Test involving a single requirement and a single target platform."""

    requirements = ("requests==2.28.1",)
    target_platforms = ("cp310-x86_64",)

    def validate_build_module(self, build_module):
        """Validate that the build module installs requests."""
        self.assertIn("requests", build_module["build-commands"][0])
        self.assertIn("requests", build_module["sources"][0]["url"])


@requires_pypi
class MultiPlatformTest(unittest.TestCase, Req2FlatpakBaseTest):
    """Test involving a single requirement with platform-specific wheels."""

    requirements = ("scikit-learn==1.1.3",)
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


@requires_pypi
class MultiReqTest(unittest.TestCase, Req2FlatpakBaseTest):
    """Test involving multiple requirements for multiple target platforms."""

    requirements = ("numpy==1.23.4", "pandas==1.5.1")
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


@requires_pypi
class EggTest(unittest.TestCase, Req2FlatpakBaseTest):
    """Test involving a package that publishes eggs."""

    requirements = ("beancount==2.3.5",)
    target_platforms = ("cp310-x86_64", "cp310-aarch64")

    def validate_build_module(self, build_module):
        """Validate that the build module installs beancount."""
        # validate that the build command includes beancount:
        self.assertIn("beancount", build_module["build-commands"][0])

        # validate that at least one beancount source has been added:
        self.assertTrue(
            any("beancount" in source["url"] for source in build_module["sources"])
        )
