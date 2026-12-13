"""Tests for the code examples in the python API guide (api.rst).

The examples are included verbatim in the documentation, between the markers
``docs_<name>_start`` and ``docs_<name>_end``. The tests keep them from going stale.

The getting-started example lives in ``README.rst``, from where the documentation includes it.
Its test runs the code from the README, see ``readme_snippet``.

All examples run offline: the responses of PyPI are replaced by prepared data.
"""

import contextlib
import json
import pathlib
import subprocess
import tempfile
import textwrap
import unittest
from collections.abc import Sequence
from contextlib import chdir
from pathlib import Path
from unittest.mock import mock_open, patch

from req2flatpak import (
    Download,
    DownloadChooser,
    FlatpakGenerator,
    Platform,
    PlatformFactory,
    PypiClient,
    Release,
    Requirement,
    RequirementsFilter,
    RequirementsParser,
)

from .markers import requires_yaml


def readme_snippet(name: str) -> str:
    """Return the code block ``docs_readme_<name>`` from the README, as shown in the docs.

    The block starts after its ``:name:`` option and ends before the comment ``docs_readme_<name>_end``.
    """
    text = (Path(__file__).parent.parent / "README.rst").read_text(encoding="utf-8")
    block = text.split(f":name: docs_readme_{name}\n")[1]
    return textwrap.dedent(block.split(f".. docs_readme_{name}_end")[0]).strip() + "\n"


def pypi_response(filenames: Sequence[str]) -> str:
    """Return a response as it would be sent by PyPI's json api."""
    return json.dumps(
        {
            "urls": [
                {
                    "filename": filename,
                    "url": f"https://files.example.org/{filename}",
                    "digests": {"sha256": "0" * 64},
                }
                for filename in filenames
            ]
        }
    )


class GettingStartedDocsTest(unittest.TestCase):
    """Documentation test: the getting-started example."""

    pypi_url = "https://pypi.org/pypi/requests/2.28.1/json"

    def test(self):
        """Run the README example in a directory with a requirements file, without network access."""
        with (
            tempfile.TemporaryDirectory() as tmp,
            chdir(tmp),
            patch.dict(
                PypiClient.cache,
                {
                    self.pypi_url: pypi_response(
                        [
                            "requests-2.28.1-cp314-cp314-manylinux_2_17_x86_64.manylinux2014_x86_64.whl",
                            "requests-2.28.1-cp314-cp314-manylinux_2_17_aarch64.manylinux2014_aarch64.whl",
                            "requests-2.28.1.tar.gz",
                        ]
                    )
                },
            ),
            patch.object(
                PlatformFactory,
                "from_flatpak_runtime",
                side_effect=lambda ref: PlatformFactory.from_string(
                    f"cp314-{ref.split('/')[1]}"
                ),
            ),
        ):
            Path("requirements.txt").write_text("requests==2.28.1\n", encoding="utf-8")
            exec(readme_snippet("python"), {})  # noqa: S102
            build_module = json.loads(
                Path("python3-packages.json").read_text(encoding="utf-8")
            )

        self.assertIn("requests", build_module["build-commands"][0])
        urls = [source["url"] for source in build_module["sources"]]
        self.assertEqual(len(urls), 2)
        self.assertTrue(any("x86_64" in url for url in urls))
        self.assertTrue(any("aarch64" in url for url in urls))


class CustomizationDocsTest(unittest.TestCase):
    """Documentation test: customize how you use req2flatpak in your own script."""

    requirements_txt = "requests == 2.28.1"
    pypi_url = "https://pypi.org/pypi/requests/2.28.1/json"

    def example(self):
        """Show how to customize req2flatpak in your own script."""
        # docs_customization_start
        # Read (or otherwise create) your requirements list:
        requirements = RequirementsParser.parse_file("requirements.txt")

        # Optionally tweak the requirements list that was parsed by req2flatpak.
        # For example, you may wish to remove package "example":
        requirements = {r for r in requirements if r.package != "example"}

        # Read target platform info precisely from a flatpak runtime...
        platform = PlatformFactory.from_flatpak_runtime(  # noqa: F841
            "org.gnome.Platform//51", installation="user"
        )

        # ...or you may want to roughly define the target platform the quick and easy way:
        platforms = [PlatformFactory.from_string("cp314-x86_64")]

        # You can use req2flatpak's built-in PypiClient,
        # or optionally query other package indices by implementing a class similar to PyPiClient:
        class MyClient(PypiClient):
            """Custom client for querying another package index instead of PyPi."""

        # Look up available releases online in the package index:
        releases = MyClient.get_releases(requirements)

        # Choose downloads with one of the ``DownloadChooser`` methods.
        # (Use ``sdist_or_wheel`` instead if you prefer source packages over wheels.)
        downloads = {
            DownloadChooser.wheel_or_sdist(release, platform)
            for release in releases
            for platform in platforms
        }

        # Optionally tweak the downloads list.

        # Optionally modify the commandline options that will be passed to pip-install
        # by defining a custom pip_install template. E.g., to silence pip warnings about the script location:
        custom_template = FlatpakGenerator.default_pip_install_template.replace(
            "pip3 install", "pip3 install --no-warn-script-location"
        )

        # Generate the flatpak build module:
        build_module = FlatpakGenerator.build_module(
            requirements, downloads, pip_install_template=custom_template
        )

        # Optionally, tweak the build module that was generated by req2flatpak.
        # For example, to provide a meaningful name for your build module:
        build_module["name"] = "my-custom-app-name"

        # Convert to JSON or YAML as you wish:
        json_str = FlatpakGenerator.build_module_as_str(
            requirements, downloads, pip_install_template=custom_template
        )
        yaml_str = FlatpakGenerator.build_module_as_yaml_str(
            requirements, downloads, pip_install_template=custom_template
        )
        # docs_customization_end
        self.assertIn("--no-warn-script-location", build_module["build-commands"][0])
        self.assertIn("--no-warn-script-location", json_str)
        self.assertIn("--no-warn-script-location", yaml_str)
        return build_module

    @requires_yaml
    def test(self):
        """Regression test to ensure that the customization example keeps working."""
        response = pypi_response(["requests-2.28.1-py3-none-any.whl"])
        with (
            patch.object(
                RequirementsParser,
                "parse_file",
                return_value=RequirementsParser.parse_string(self.requirements_txt),
            ),
            patch.object(PypiClient, "cache", {self.pypi_url: response}),
            # The example reads the platform from a flatpak runtime, which would need
            # flatpak and the installed runtime. Neither is available on CI runners,
            # so the call is replaced by a platform that needs no external resources.
            patch.object(
                PlatformFactory,
                "from_flatpak_runtime",
                return_value=PlatformFactory.from_string("cp314-x86_64"),
            ),
        ):
            build_module = self.example()

        self.assertTrue(build_module["build-commands"])
        self.assertTrue(build_module["sources"])
        self.assertEqual(build_module["sources"][0]["type"], "file")
        self.assertIn("requests", build_module["build-commands"][0])
        self.assertIn("requests", build_module["sources"][0]["url"])


class RequirementsParserDocsTest(unittest.TestCase):
    """Documentation test: parse a requirements file."""

    requirements_txt = """
    # some popular python packages as exemplary requirements:
    numpy == 1.23.4
    pandas == 1.5.1
    matplotlib == 3.6.1
    scikit-learn == 1.1.3
    """

    def example(self):
        """Demonstrates how to parse a requirements.txt file."""
        # docs_requirements_parser_start
        # Read requirements from a requirements.txt file:
        requirements = RequirementsParser.parse_file("requirements.txt")
        # docs_requirements_parser_end
        return requirements

    def test(self):
        """Ensures that the code example keeps working."""

        def mocked_pathlib_path_read_text(*_, **__) -> str:
            """Mock pathlib.Path.read_text."""
            return self.requirements_txt

        with patch.object(pathlib.Path, "read_text", mocked_pathlib_path_read_text):
            requirements = self.example()

        self.assertEqual(len(requirements), 4)


class DocsBaseTest(unittest.TestCase):
    """Base class for documentation tests of examples that read a requirements file and query PyPI.

    The examples in the documentation call ``RequirementsParser.parse_file("requirements.txt")``
    and ``PypiClient.get_releases(...)`` like a user would. This class lets such examples run
    unchanged, but offline and without a real file:

    - ``parse_file`` returns the requirements in ``requirements_txt``
      (subclasses may override it)
    - ``PypiClient.cache`` holds prepared responses for the packages ``foo``, ``Jinja2``
      and ``bar``, so that PyPI is not queried
    - both patches are undone after each test

    ``urls`` helps with checking which files a build module downloads.
    """

    requirements_txt = "foo==1.0\nJinja2==3.1.6"

    foo_filenames = (
        "foo-1.0-cp314-cp314-manylinux_2_17_x86_64.manylinux2014_x86_64.whl",
        "foo-1.0-cp314-cp314-manylinux_2_17_aarch64.manylinux2014_aarch64.whl",
        "foo-1.0.tar.gz",
    )
    jinja2_filenames = ("Jinja2-3.1.6-py3-none-any.whl",)
    bar_filenames = (
        "bar-3.0-cp314-cp314-manylinux_2_17_x86_64.manylinux2014_x86_64.whl",
        "bar-3.0.tar.gz",
    )

    def setUp(self):
        """Replace the requirements file and the responses of PyPI."""
        cache = {
            "https://pypi.org/pypi/foo/1.0/json": pypi_response(self.foo_filenames),
            "https://pypi.org/pypi/Jinja2/3.1.6/json": pypi_response(
                self.jinja2_filenames
            ),
            "https://pypi.org/pypi/bar/3.0/json": pypi_response(self.bar_filenames),
        }
        patcher = patch.object(PypiClient, "cache", cache)
        patcher.start()
        self.addCleanup(patcher.stop)
        patcher = patch.object(
            RequirementsParser,
            "parse_file",
            return_value=RequirementsParser.parse_string(self.requirements_txt),
        )
        patcher.start()
        self.addCleanup(patcher.stop)

    def urls(self, build_module: dict) -> list[str]:
        """Return the file names of the downloads in the build module."""
        return [source["url"].rsplit("/", 1)[-1] for source in build_module["sources"]]


class SkipPackagesDocsTest(DocsBaseTest):
    """Documentation test: skip packages, e.g., because the runtime already provides them."""

    def example(self):
        """Show how to leave out packages that shall not be installed."""
        # docs_skip_start
        platforms = [PlatformFactory.from_string("cp314-x86_64")]
        requirements = RequirementsParser.parse_file("requirements.txt")

        # Remove the packages that this build module shall not install,
        # for example because the runtime provides them already.
        # Do this before querying PyPI, so that nothing is downloaded or installed for them.
        # (canonicalize_name makes "Jinja2", "jinja2" and "JINJA2" the same name.)
        from packaging.utils import canonicalize_name

        skipped_packages = {"jinja2", "markupsafe"}
        requirements = [
            r
            for r in requirements
            if canonicalize_name(r.package) not in skipped_packages
        ]

        releases = PypiClient.get_releases(requirements)
        downloads = {
            DownloadChooser.wheel_or_sdist(release, platform)
            for release in releases
            for platform in platforms
        }
        build_module = FlatpakGenerator.build_module(requirements, downloads)
        # docs_skip_end
        return build_module

    def test(self):
        """Ensure that skipped packages appear neither in the command nor in the sources."""
        build_module = self.example()
        self.assertIn("foo", build_module["build-commands"][0])
        self.assertNotIn("Jinja2", build_module["build-commands"][0])
        self.assertTrue(all("Jinja2" not in u for u in self.urls(build_module)))
        self.assertTrue(self.urls(build_module))


class FlatpakRuntimeDocsTest(DocsBaseTest):
    """Documentation test: read the target platform from a flatpak runtime."""

    def example(self):
        """Show how to read the platform from a runtime, and how to skip packages it provides."""
        # docs_flatpak_runtime_start
        # Read platform info from a flatpak runtime,
        # including what packages come pre-installed with the runtime:
        platform = PlatformFactory.from_flatpak_runtime(
            "org.gnome.Platform//51", installation="user"
        )

        # Skip requirements that the runtime already satisfies:
        requirements = RequirementsParser.parse_file("requirements.txt")
        requirements = RequirementsFilter.omit_installed(requirements, platform)

        # Now proceed as usual to create the flatpak build module:
        releases = PypiClient.get_releases(requirements)
        downloads = {
            DownloadChooser.wheel_or_sdist(release, platform) for release in releases
        }
        build_module = FlatpakGenerator.build_module(requirements, downloads)
        # docs_flatpak_runtime_end
        return build_module, platform

    def test(self):
        """Ensure that the platform is read, and the installed package is skipped."""
        probe_output = {
            "implementation": "CPython",
            "python_version": ["3", "14", "9"],
            "glibc": "glibc 2.44",
            "machine": "x86_64",
            "packages": {"Jinja2": "3.1.6"},
            "tags": [
                "cp314-cp314-manylinux_2_44_x86_64",
                "cp314-cp314-manylinux_2_17_x86_64",
                "py3-none-any",
            ],
        }
        result = subprocess.CompletedProcess([], 0, json.dumps(probe_output), "")
        with patch("subprocess.run", return_value=result):
            build_module, platform = self.example()
        self.assertEqual(platform.runtime, "org.gnome.Platform//51")
        self.assertEqual(platform.installed_packages, {"jinja2": "3.1.6"})
        self.assertEqual(self.urls(build_module), [self.foo_filenames[0]])
        self.assertNotIn("Jinja2", build_module["build-commands"][0])


class PlatformFactoryDocsTest(unittest.TestCase):
    """Documentation test: create a platform object from a string."""

    def example(self):
        """Demonstrates how to create a platform object from string."""
        # docs_platform_factory_start
        platform = PlatformFactory.from_string("cp314-x86_64")
        # docs_platform_factory_end
        return platform

    def test(self):
        """Ensures that the code example keeps working."""
        platform = self.example()
        self.assertEqual(platform.python_version, ["3", "14"])
        self.assertTrue(any("x86_64" in tag for tag in platform.python_tags))
        self.assertTrue(all("aarch" not in tag for tag in platform.python_tags))


class PlatformStringDocsTest(unittest.TestCase):
    """Documentation test: choose the target platform."""

    def test_platform_strings(self):
        """Show how to create one or several platforms from strings."""
        # docs_platforms_start
        # The format is "<python version>-<architecture>".
        # Create one platform object per target platform:
        platforms = [
            PlatformFactory.from_string("cp314-x86_64"),
            PlatformFactory.from_string("cp314-aarch64"),
        ]

        # The same, without parsing a string:
        platform = PlatformFactory.from_python_version_and_arch(
            minor_version=14, arch="aarch64"
        )

        # The tags are generated for glibc up to version 2.35 by default.
        # If the target platform has a newer glibc, set manylinux_max
        # to its minor version, e.g., to 44 for glibc 2.44:
        newer_platform = PlatformFactory.from_python_version_and_arch(
            minor_version=14, arch="x86_64", manylinux_max=44
        )
        # docs_platforms_end
        self.assertEqual(platforms[1], platform)
        self.assertEqual(
            newer_platform.python_tags[0], "cp314-cp314-manylinux_2_44_x86_64"
        )
        self.assertEqual(platform.python_version, ["3", "14"])
        self.assertIn("cp314-cp314-manylinux_2_28_aarch64", platform.python_tags)

    def test_platform_from_platform_info(self):
        """Show how to use the output of ``req2flatpak --platform-info``."""
        platform_info = (
            '{"python_version": ["3", "14", "0"], '
            '"python_tags": ["cp314-cp314-manylinux_2_28_x86_64", "py3-none-any"]}'
        )
        with patch("builtins.open", mock_open(read_data=platform_info)):
            # docs_platform_info_start
            # Run "req2flatpak --platform-info" on the target system and save the output to a file.
            # Then create a platform object from the data in this file:
            platform = PlatformFactory.from_file("platform-info.json")
            # docs_platform_info_end
        self.assertEqual(platform.python_version, ["3", "14", "0"])
        self.assertEqual(len(platform.python_tags), 2)


class PypiClientDocsTest(unittest.TestCase):
    """Documentation test: query PyPI, with and without a cache."""

    requirements = RequirementsParser.parse_string("requests == 2.28.1")

    def setUp(self):
        """Create a fresh cache for each test."""
        self.cache = {
            "https://pypi.org/pypi/requests/2.28.1/json": (
                Path(__file__).parent / "test_pypi_client_requests2.28.1.json"
            ).read_text(encoding="utf-8")
        }

    def example(self, requirements: list[Requirement]) -> list[Release]:
        """Demonstrates how to use PypiClient."""
        # docs_pypi_client1_start
        releases = PypiClient.get_releases(requirements)
        # docs_pypi_client1_end
        return releases

    def example_with_caching(self, requirements: list[Requirement]) -> list[Release]:
        """Demonstrates how to use caching when querying pypi."""
        # pylint: disable=import-outside-toplevel
        # docs_pypi_client2_start
        import shelve

        with shelve.open("pypi_cache.tmp") as cache:
            PypiClient.cache = cache
            releases = PypiClient.get_releases(requirements)
        # docs_pypi_client2_end
        return releases

    def test(self):
        """Ensures that example keeps working."""
        with patch.object(PypiClient, "cache", self.cache):
            releases = self.example(self.requirements)
        self.assertEqual(len(releases), 1)
        self.assertEqual(releases[0].package, "requests")

    def test_with_caching(self):
        """Ensures that example_with_caching keeps working."""

        def mocked_shelve_open(*_, **__):
            """Mock ``shelve.open`` by returning a simple dict to be used as cache."""
            return contextlib.nullcontext(enter_result=self.cache)

        with (
            patch("shelve.open", new=mocked_shelve_open),
            patch.object(PypiClient, "cache", {}),
        ):
            releases = self.example_with_caching(self.requirements)
            self.assertEqual(len(releases), 1)
            self.assertEqual(releases[0].package, "requests")


class DownloadChooserDocsTest(unittest.TestCase):
    """Documentation test: choose a download for a target platform."""

    # pylint: disable=line-too-long
    release = Release(
        package="scikit-learn",
        version="1.1.3",
        downloads=[
            Download(
                package="scikit-learn",
                version="1.1.3",
                filename="scikit_learn-1.1.3-cp310-cp310-macosx_10_9_x86_64.whl",
                url="https://files.pythonhosted.org/packages/22/17/0b7adb6df00a30bc2c4a9e30e7f1c0c611035e2a5e22721b1bec0c2a5ffc/scikit_learn-1.1.3-cp310-cp310-macosx_10_9_x86_64.whl",
                sha256="8e9dd76c7274055d1acf4526b8efb16a3531c26dcda714a0c16da99bf9d41900",
            ),
            Download(
                package="scikit-learn",
                version="1.1.3",
                filename="scikit_learn-1.1.3-cp310-cp310-manylinux_2_17_aarch64.manylinux2014_aarch64.whl",
                url="https://files.pythonhosted.org/packages/23/b9/78099838802cca1c8bfd985212c2df098a062e9b1df70845764e65685e3e/scikit_learn-1.1.3-cp310-cp310-manylinux_2_17_aarch64.manylinux2014_aarch64.whl",
                sha256="da5a2e95fef9805b1750e4abda4e834bf8835d26fc709a391543b53feee7bd0e",
            ),
            Download(
                package="scikit-learn",
                version="1.1.3",
                filename="scikit_learn-1.1.3-cp310-cp310-manylinux_2_17_x86_64.manylinux2014_x86_64.whl",
                url="https://files.pythonhosted.org/packages/23/b6/5d339516e3fbb6cde8ad87e85d9f17a3270c9e508c860785f0b6239ea33a/scikit_learn-1.1.3-cp310-cp310-manylinux_2_17_x86_64.manylinux2014_x86_64.whl",
                sha256="701181792a28c82fecae12adb5d15d0ecf57bffab7cf4bdbb52c7b3fd428d540",
            ),
            Download(
                package="scikit-learn",
                version="1.1.3",
                filename="scikit_learn-1.1.3-cp310-cp310-win_amd64.whl",
                url="https://files.pythonhosted.org/packages/fe/28/2b78c8efceeb07e73cef24af458dd8241cc6c4b39abc7bf375ba38b07d28/scikit_learn-1.1.3-cp310-cp310-win_amd64.whl",
                sha256="30e27721adc308e8fd9f419f43068e43490005f911edf4476a9e585059fa8a83",
            ),
            Download(
                package="scikit-learn",
                version="1.1.3",
                filename="scikit_learn-1.1.3-cp38-cp38-manylinux_2_17_aarch64.manylinux2014_aarch64.whl",
                url="https://files.pythonhosted.org/packages/0b/b2/317c4f9001567057cd197eb56a4baeb3567da86509c890d2ed9edac5ffa8/scikit_learn-1.1.3-cp38-cp38-manylinux_2_17_aarch64.manylinux2014_aarch64.whl",
                sha256="cd55c6fbef7608dbce1f22baf289dfcc6eb323247daa3c3542f73d389c724786",
            ),
            Download(
                package="scikit-learn",
                version="1.1.3",
                filename="scikit_learn-1.1.3-cp38-cp38-manylinux_2_17_x86_64.manylinux2014_x86_64.whl",
                url="https://files.pythonhosted.org/packages/f9/90/b76a42bb6e97d3296787c8926e7610b0485918a2efa219a9614eb1a068b2/scikit_learn-1.1.3-cp38-cp38-manylinux_2_17_x86_64.manylinux2014_x86_64.whl",
                sha256="38814f66285318f2e241305cca545eaa9b4126c65aa5dd78c69371f235f78e2b",
            ),
            Download(
                package="scikit-learn",
                version="1.1.3",
                filename="scikit_learn-1.1.3-cp38-cp38-win_amd64.whl",
                url="https://files.pythonhosted.org/packages/67/41/55197045c3ea6b443977eb0222a98b4f5276a3aae3856baa57f39fdfea8e/scikit_learn-1.1.3-cp38-cp38-win_amd64.whl",
                sha256="f4931f2a6c06e02c6c17a05f8ae397e2545965bc7a0a6cb38c8cd7d4fba8624d",
            ),
        ],
    )

    def example(self, release: Release, platform: Platform) -> Download | None:
        """Demonstrates how to use the DownloadChooser class."""
        # docs_download_chooser_start
        # choose the best wheel for a target platform:
        wheel = DownloadChooser.wheel(release, platform)
        # docs_download_chooser_end
        return wheel

    def test(self):
        """Ensures that the code example keeps working."""
        platform = PlatformFactory.from_string("cp310-x86_64")
        wheel = self.example(self.release, platform)
        if wheel is None:
            self.fail("No wheel was chosen.")
        self.assertTrue(wheel.is_wheel)
        self.assertEqual(wheel.arch, "x86_64")
        self.assertIn("scikit_learn", wheel.filename)
        self.assertIn("cp310", wheel.filename)
        self.assertIn("manylinux", wheel.filename)


class SourcePackagesDocsTest(DocsBaseTest):
    """Documentation test: use source packages instead of binary wheels."""

    def example(self):
        """Show how to prefer source packages over wheels."""
        # docs_sdist_start
        platforms = [PlatformFactory.from_string("cp314-x86_64")]
        requirements = RequirementsParser.parse_file("requirements.txt")
        releases = PypiClient.get_releases(requirements)

        # sdist_or_wheel prefers the source package,
        # and falls back to a wheel if a release has no source package:
        downloads = {
            DownloadChooser.sdist_or_wheel(release, platform)
            for release in releases
            for platform in platforms
        }

        build_module = FlatpakGenerator.build_module(requirements, downloads)
        # docs_sdist_end
        return build_module

    def test(self):
        """Ensure that sdists are chosen, and wheels only if no sdist exists."""
        build_module = self.example()
        self.assertEqual(
            self.urls(build_module),
            [self.jinja2_filenames[0], "foo-1.0.tar.gz"],
        )


class CustomChooserDocsTest(DocsBaseTest):
    """Documentation test: use source packages, except for packages that are difficult to build."""

    requirements_txt = "foo==1.0\nbar==3.0"

    def example(self):
        """Show how to write your own function for choosing downloads."""
        # docs_custom_chooser_start
        platforms = [PlatformFactory.from_string("cp314-x86_64")]
        requirements = RequirementsParser.parse_file("requirements.txt")
        releases = PypiClient.get_releases(requirements)

        # Packages that are difficult to build from source,
        # and that shall be installed from binary wheels:
        install_as_wheel = {"bar", "scipy"}

        def choose_download(release, platform):
            """Prefer source packages, except for the packages listed above."""
            if release.package in install_as_wheel:
                return DownloadChooser.wheel_or_sdist(release, platform)
            return DownloadChooser.sdist_or_wheel(release, platform)

        downloads = {
            choose_download(release, platform)
            for release in releases
            for platform in platforms
        }
        build_module = FlatpakGenerator.build_module(requirements, downloads)
        # docs_custom_chooser_end
        return build_module

    def test(self):
        """Ensure that bar is installed from a wheel and foo from its sdist."""
        build_module = self.example()
        self.assertEqual(
            self.urls(build_module), [self.bar_filenames[0], "foo-1.0.tar.gz"]
        )


class FlatpakGeneratorDocsTest(unittest.TestCase):
    """Documentation test: generate a build module."""

    def setUp(self):
        """Create fresh data for each test, like a user would hold in a script."""
        self.requirements = [
            Requirement(package="scikit-learn", version="1.1.3"),
            Requirement(package="requests", version="2.28.1"),
        ]

        # pylint: disable=line-too-long
        self.downloads = {
            Download(
                package="scikit-learn",
                version="1.1.3",
                filename="scikit_learn-1.1.3-cp310-cp310-manylinux_2_17_x86_64.manylinux2014_x86_64.whl",
                url="https://files.pythonhosted.org/packages/23/b6/5d339516e3fbb6cde8ad87e85d9f17a3270c9e508c860785f0b6239ea33a/scikit_learn-1.1.3-cp310-cp310-manylinux_2_17_x86_64.manylinux2014_x86_64.whl",
                sha256="701181792a28c82fecae12adb5d15d0ecf57bffab7cf4bdbb52c7b3fd428d540",
            ),
            Download(
                package="requests",
                version="2.28.1",
                filename="requests-2.28.1-py3-none-any.whl",
                url="https://files.pythonhosted.org/packages/ca/91/6d9b8ccacd0412c08820f72cebaa4f0c0441b5cda699c90f618b6f8a1b42/requests-2.28.1-py3-none-any.whl",
                sha256="8fefa2a1a1365bf5520aac41836fbee479da67864514bdb821f31ce07ce65349",
            ),
        }

    def example(self, requirements, downloads):
        """Demonstrates how to generate a build module."""
        # docs_flatpak_generator_start
        # generate a flatpak build module:
        build_module = FlatpakGenerator.build_module(requirements, downloads)
        # docs_flatpak_generator_end
        return build_module

    def test(self):
        """Ensures that the code example keeps working."""
        build_module = self.example(self.requirements, self.downloads)
        self.assertIn("scikit-learn", build_module["build-commands"][0])
        self.assertIn("requests", build_module["build-commands"][0])
        self.assertTrue(
            any("scikit_learn" in source["url"] for source in build_module["sources"])
        )
        self.assertTrue(
            any("requests" in source["url"] for source in build_module["sources"])
        )


class PipOptionsDocsTest(DocsBaseTest):
    """Documentation test: change the options of the pip command, for example to let pip resolve dependencies."""

    def example(self):
        """Show how to change the options of the pip command."""
        # docs_pip_options_start
        platforms = [PlatformFactory.from_string("cp314-x86_64")]
        requirements = RequirementsParser.parse_file("requirements.txt")
        releases = PypiClient.get_releases(requirements)
        downloads = {
            DownloadChooser.wheel_or_sdist(release, platform)
            for release in releases
            for platform in platforms
        }

        # The build module runs a pip command to install the downloaded packages.
        # To change it, pass your own command as the pip_install_template argument.
        # Here, the default command is modified: one option is removed and one is added:
        pip_install_template = FlatpakGenerator.default_pip_install_template.replace(
            " --no-deps", ""
        ).replace("pip3 install", "pip3 install --no-warn-script-location")
        build_module = FlatpakGenerator.build_module(
            requirements, downloads, pip_install_template=pip_install_template
        )
        # docs_pip_options_end
        return build_module

    def test(self):
        """Ensure that the option ends up in the build command."""
        build_module = self.example()
        command = build_module["build-commands"][0]
        self.assertIn("pip3 install --no-warn-script-location --verbose", command)
        self.assertTrue(command.rstrip().endswith("foo Jinja2"))
