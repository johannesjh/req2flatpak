"""Tests for req2flatpak's commandline interface."""

import io
import json
import platform as platform_module
import subprocess
import sys
import tempfile
import traceback
import unittest
from contextlib import nullcontext, redirect_stderr, redirect_stdout
from dataclasses import asdict
from pathlib import Path
from unittest.mock import patch

import req2flatpak
from req2flatpak import (
    Download,
    DownloadChooser,
    Platform,
    PlatformFactory,
    PypiClient,
    Release,
)

from .markers import requires_yaml


def run_cli(*args: str, stdin: str | None = None) -> tuple[int, str, str]:
    """Run ``req2flatpak.main()`` in-process, return (exit code, stdout, stderr).

    Nothing is mocked. Only ``sys.argv`` and ``sys.stdin`` are set from the
    arguments, and stdout and stderr are captured.
    Like the python interpreter, an uncaught exception gives exit code 1,
    and its traceback is written to stderr.
    """
    stdout, stderr = io.StringIO(), io.StringIO()
    code = 0
    with (
        patch.object(sys, "argv", ["req2flatpak", *args]),
        patch.object(sys, "stdin", io.StringIO(stdin or "")),
        redirect_stdout(stdout),
        redirect_stderr(stderr),
    ):
        try:
            req2flatpak.main()
        except SystemExit as exit_:
            code = int(exit_.code or 0)
        except Exception:  # noqa: BLE001  # mimic the interpreter
            traceback.print_exc()
            code = 1
    return code, stdout.getvalue(), stderr.getvalue()


def run_cli_with_mocked_pypi(
    *args: str, stdin: str | None = None, releases: list[Release] | None = None
) -> tuple[int, str, str, list]:
    """Run the CLI like ``run_cli``, with the access to PyPI replaced by a mock.

    The target platform is cp310-x86_64. The mock returns ``releases`` (default: none).
    Returns (exit code, stdout, stderr, requirements that were queried from PyPI).
    """
    queried = []

    def mocked_get_releases(requirements):
        queried.append(requirements)
        return releases or []

    with (
        patch.object(PypiClient, "cache", {}),
        patch.object(PypiClient, "get_releases", side_effect=mocked_get_releases),
    ):
        code, stdout, stderr = run_cli(
            "--target-platforms", "cp310-x86_64", *args, stdin=stdin
        )
    return code, stdout, stderr, queried


class PlatformInfoTest(unittest.TestCase):
    """Tests for ``--platform-info`` and ``--installed-packages``."""

    canned_flatpak_result = subprocess.CompletedProcess(
        args=[],
        returncode=0,
        stdout=json.dumps(
            {
                "implementation": "CPython",
                "python_version": ["3", "14", "9"],
                "glibc": "glibc 2.44",
                "machine": "x86_64",
                "packages": {"Jinja2": "3.1.6"},
                "tags": ["cp314-cp314-manylinux_2_44_x86_64", "py3-none-any"],
            }
        )
        + "\n",
        stderr="",
    )
    """Test data: a fixed result of running the platform probe with flatpak.

    It is meant as the ``return_value`` of the replaced ``subprocess.run``.
    """

    def run_cli_with_mocked_flatpak(self, *args, **kwargs):
        """Run the CLI like ``run_cli``, with ``subprocess.run`` replaced by a mock.

        The keyword arguments are passed to ``patch``, e.g. ``return_value``.
        The mock is available as ``self.subprocess_run``.
        """
        with patch("subprocess.run", **kwargs) as self.subprocess_run:
            return run_cli(*args)

    def test_platform_info_probes_current_platform(self):
        """Ensure that the current platform is probed, without a runtime."""
        code, stdout, _ = self.run_cli_with_mocked_flatpak("--platform-info")
        self.assertEqual(code, 0)
        info = json.loads(stdout)
        self.assertEqual(
            info["python_version"], list(platform_module.python_version_tuple())
        )
        self.assertEqual(info["arch"], platform_module.machine())
        self.assertIsNone(info["runtime"])
        self.assertIn("packaging", info["installed_packages"])
        self.assertTrue(info["python_tags"])
        self.subprocess_run.assert_not_called()

    def test_platform_info_with_ref_probes_runtime(self):
        """Ensure that the platform of a runtime is printed, and --user is passed."""
        code, stdout, _ = self.run_cli_with_mocked_flatpak(
            "--platform-info",
            "org.gnome.Platform//51",
            "--user",
            return_value=self.canned_flatpak_result,
        )
        self.assertEqual(code, 0)
        data = json.loads(stdout)
        self.assertEqual(
            list(data),
            [
                "python_version",
                "python_tags",
                "arch",
                "glibc_version",
                "runtime",
                "installed_packages",
            ],
        )
        self.assertEqual(data["runtime"], "org.gnome.Platform//51")

    def test_installation_option_is_passed_to_flatpak(self):
        """Ensure that --installation reaches flatpak."""
        self.run_cli_with_mocked_flatpak(
            "--platform-info",
            "x//1",
            "--installation",
            "mine",
            return_value=self.canned_flatpak_result,
        )
        self.assertEqual(
            self.subprocess_run.call_args.args[0][2], "--installation=mine"
        )

    def test_installed_packages_prints_requirements_format(self):
        """Ensure that installed packages are printed in requirements format."""
        code, stdout, _ = self.run_cli_with_mocked_flatpak("--installed-packages")
        self.assertEqual(code, 0)
        self.assertRegex(stdout, r"(?m)^packaging==\S+$")

    def test_installed_packages_with_ref_probes_runtime(self):
        """Ensure that the packages of a runtime are printed, and --user is passed."""
        code, stdout, _ = self.run_cli_with_mocked_flatpak(
            "--installed-packages",
            "org.gnome.Platform//51",
            "--user",
            return_value=self.canned_flatpak_result,
        )
        self.assertEqual(code, 0)
        self.assertRegex(stdout, r"(?m)^jinja2==\S+$")
        self.assertNotIn("packaging==", stdout)
        self.assertEqual(self.subprocess_run.call_args.args[0][2], "--user")

    def test_installation_options_without_ref_fail(self):
        """Ensure that --user and friends are rejected without a ref."""
        for args in [
            ("--user",),
            ("--platform-info", "--system"),
            ("--installed-packages", "--user"),
        ]:
            with self.subTest(args=args):
                code, _, stderr = self.run_cli_with_mocked_flatpak(*args)
                self.assertNotEqual(code, 0)
                self.assertIn("require --platform-info REF", stderr)

    def test_user_and_system_together_fail(self):
        """Ensure that only one of the installation options is allowed."""
        code, _, _ = self.run_cli_with_mocked_flatpak(
            "--platform-info", "x//1", "--user", "--system"
        )
        self.assertNotEqual(code, 0)

    def test_missing_flatpak_command_fails(self):
        """Ensure that a missing flatpak command is reported."""
        code, stdout, stderr = self.run_cli_with_mocked_flatpak(
            "--platform-info", "x//1", side_effect=FileNotFoundError
        )
        self.assertNotEqual(code, 0)
        self.assertEqual(stdout, "")
        self.assertIn("'flatpak' command", stderr)


class RequirementsInputTest(unittest.TestCase):
    """Tests for how requirements are given: ``--requirements-file`` and stdin."""

    requirement = "requests==2.28.1"

    def test_requirements_file_is_read(self):
        """Verify that requirements are read from the requirements file."""
        with tempfile.TemporaryDirectory() as tmp:
            req_file = Path(tmp) / "requirements.txt"
            req_file.write_text(self.requirement, encoding="utf-8")
            _, _, _, queried = run_cli_with_mocked_pypi(
                "--requirements-file", str(req_file)
            )
        self.assertEqual([r.package for r in queried[0]], ["requests"])

    def test_dash_as_requirements_file_reads_stdin(self):
        """Verify that "-" as requirements file reads the requirements from stdin."""
        _, _, _, queried = run_cli_with_mocked_pypi(
            "--requirements-file", "-", stdin=self.requirement
        )
        self.assertEqual([r.package for r in queried[0]], ["requests"])


class TargetPlatformsTest(unittest.TestCase):
    """Tests for ``-t`` with files and strings."""

    def setUp(self):
        """Create a platform info file, and replace the access to PyPI."""
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.file = Path(directory.name) / "gnome.platforminfo.json"
        self.file.write_text(
            json.dumps(
                asdict(
                    Platform(
                        python_version=["3", "14", "9"],
                        python_tags=["cp314-cp314-manylinux_2_44_x86_64"],
                    )
                )
            )
        )
        self.platforms = []

        def wheel_or_sdist(release, platform):
            self.platforms.append(platform)
            return Download(
                package="foo",
                version="1.0",
                filename="foo-1.0.tar.gz",
                url="https://example.org/foo-1.0.tar.gz",
                sha256="0" * 64,
            )

        patchers = [
            patch.object(
                PypiClient, "get_releases", return_value=[Release("foo", "1.0")]
            ),
            patch.object(DownloadChooser, "wheel_or_sdist", side_effect=wheel_or_sdist),
        ]
        for patcher in patchers:
            patcher.start()
            self.addCleanup(patcher.stop)

    def exit_code_for_targets(self, *targets: str) -> int:
        """Run the CLI like ``run_cli`` for the target platforms, return the exit code.

        PyPI and the download chooser are already replaced by ``setUp``.
        """
        code, _, _ = run_cli("--requirements", "foo==1.0", "-t", *targets)
        return code

    def test_platform_info_file_is_used(self):
        """Ensure that a platform info file is used as target platform."""
        self.assertEqual(self.exit_code_for_targets(str(self.file)), 0)
        self.assertEqual(self.platforms, [PlatformFactory.from_file(self.file)])

    def test_short_string_is_used(self):
        """Ensure that short strings still work."""
        self.assertEqual(self.exit_code_for_targets("314-x86_64"), 0)
        self.assertEqual(self.platforms, [PlatformFactory.from_string("314-x86_64")])

    def test_files_and_strings_can_be_mixed_in_order(self):
        """Ensure that files and strings can be mixed."""
        self.assertEqual(self.exit_code_for_targets("314-aarch64", str(self.file)), 0)
        self.assertEqual(
            self.platforms,
            [
                PlatformFactory.from_string("314-aarch64"),
                PlatformFactory.from_file(self.file),
            ],
        )

    def test_unusable_targets_fail(self):
        """Ensure that unusable target platforms are errors."""
        for target in [
            "missing.platforminfo.json",
            "garbage",
            "314-riscv",
            "314-x86_64 314-aarch64",
        ]:
            with self.subTest(target=target):
                self.assertNotEqual(self.exit_code_for_targets(target), 0)
        self.assertEqual(self.platforms, [])

    def test_invalid_platform_info_file_fails(self):
        """Ensure that an invalid file is an error."""
        self.file.write_text('{"python_version": []}')
        self.assertNotEqual(self.exit_code_for_targets(str(self.file)), 0)


class OutputTest(unittest.TestCase):
    """Tests for ``--outfile`` and the output format."""

    requirement = "requests==2.28.1"

    def test_json_goes_to_stdout_by_default(self):
        """Verify that json is written to stdout if no output file is given."""
        _, stdout, _, _ = run_cli_with_mocked_pypi("--requirements", self.requirement)
        self.assertIn("build-commands", json.loads(stdout))

    def test_outfile_is_written(self):
        """Verify that the build module is written to the output file."""
        with tempfile.TemporaryDirectory() as tmp:
            outfile = Path(tmp) / "build-module.json"
            run_cli_with_mocked_pypi(
                "--requirements", self.requirement, "--outfile", str(outfile)
            )
            self.assertIn(
                "build-commands", json.loads(outfile.read_text(encoding="utf-8"))
            )

    @requires_yaml
    def test_yaml_extension_selects_yaml_output(self):
        """Verify that a .yaml extension of the output file selects yaml output."""
        with tempfile.TemporaryDirectory() as tmp:
            outfile = Path(tmp) / "build-module.yaml"
            run_cli_with_mocked_pypi(
                "--requirements", self.requirement, "--outfile", str(outfile)
            )
            self.assertTrue(
                outfile.read_text(encoding="utf-8").startswith("# Generated by")
            )

    def test_failed_run_leaves_no_outfile(self):
        """Verify that a failing run does not leave an empty output file behind."""
        with tempfile.TemporaryDirectory() as tmp:
            outfile = Path(tmp) / "build-module.json"
            code, _, _, _ = run_cli_with_mocked_pypi(
                "--requirements", "requests>=2", "--outfile", str(outfile)
            )
            self.assertNotEqual(code, 0)
            self.assertFalse(outfile.exists())


class CacheOptionTest(unittest.TestCase):
    """Test that the ``--cache`` option also works when the cache is still empty."""

    def test_empty_shelf_is_used_as_cache(self):
        """Verify that an empty shelf is used, and not replaced by a plain dict."""
        # an empty shelf is falsy, just like an empty dict:
        empty_shelf: dict = {}
        caches_used = []

        def mocked_get_releases(_requirements):
            caches_used.append(PypiClient.cache)
            return []

        with (
            patch("shelve.open", return_value=nullcontext(empty_shelf)),
            patch.object(PypiClient, "cache", {}),
            patch.object(PypiClient, "get_releases", side_effect=mocked_get_releases),
        ):
            run_cli(
                "--requirements",
                "requests==2.28.1",
                "--target-platforms",
                "cp310-x86_64",
                "--cache",
            )

        self.assertEqual(len(caches_used), 1)
        self.assertIs(caches_used[0], empty_shelf)


class MissingDownloadTest(unittest.TestCase):
    """Test the error for packages without a suitable download."""

    windows_only = Release(
        package="winonly",
        version="1.0",
        downloads=[
            Download(
                package="winonly",
                version="1.0",
                filename="winonly-1.0-cp310-cp310-win_amd64.whl",
                url="https://example.org/winonly-1.0-cp310-cp310-win_amd64.whl",
                sha256="0" * 64,
            )
        ],
    )

    def test_error_names_package_and_python_version(self):
        """Verify the error message names package, version and python version."""
        code, _, stderr, _ = run_cli_with_mocked_pypi(
            "--requirements", "winonly==1.0", releases=[self.windows_only]
        )
        self.assertNotEqual(code, 0)
        self.assertIn("winonly==1.0", stderr)
        self.assertIn("3.10", stderr)
