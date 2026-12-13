"""Automated tests for reading platform info from a flatpak runtime.

No test runs flatpak: the calls of ``subprocess.run`` are replaced.
"""

import ast
import inspect
import json
import subprocess
import sys
import unittest
from unittest.mock import patch

from req2flatpak import (
    Platform,
    PlatformFactory,
    PlatformProbeError,
    _probe,
)

PROBE_OUTPUT = {
    "implementation": "CPython",
    "python_version": ["3", "14", "9"],
    "glibc": "glibc 2.44",
    "machine": "x86_64",
    "packages": {"Jinja2": "3.1.6", "MarkupSafe": "3.0.2", "jinja2": "0.0"},
    "tags": ["cp314-cp314-manylinux_2_44_x86_64", "py3-none-any"],
}


def completed(stdout="", stderr="", returncode=0):
    """Return what ``subprocess.run`` returns for a finished process."""
    return subprocess.CompletedProcess(
        args=[], returncode=returncode, stdout=stdout, stderr=stderr
    )


def probe_result(**changes):
    """Return a successful result of the probe, with optional changes."""
    return completed(stdout=json.dumps({**PROBE_OUTPUT, **changes}) + "\n")


class ProbeTest(unittest.TestCase):
    """Tests for the function that runs inside the flatpak runtime."""

    def test_structure(self):
        """Ensure that the probe returns the facts with the agreed keys."""
        data = _probe()
        self.assertEqual(
            set(data),
            {
                "implementation",
                "python_version",
                "glibc",
                "machine",
                "packages",
                "tags",
            },
        )
        self.assertEqual(data["implementation"], "CPython")
        self.assertEqual(len(data["python_version"]), 3)
        self.assertTrue(data["glibc"].startswith("glibc "))
        self.assertIn("packaging", {name.lower() for name in data["packages"]})
        self.assertIn("py3-none-any", data["tags"])
        json.dumps(data)

    def test_is_self_contained(self):
        """Ensure that the source code runs without the req2flatpak module.

        This matters because only the source text of the probe is sent to the
        python of a flatpak runtime, which does not have req2flatpak.
        """
        source = inspect.getsource(_probe)
        namespace: dict = {}
        exec(source, namespace)  # noqa: S102  # runs our own source code
        data = namespace["_probe"]()
        self.assertEqual(data["implementation"], "CPython")

    def test_is_python38_syntax(self):
        """Ensure that the source code parses as python 3.8.

        The probe is run on the python of flatpak runtimes, so it has to stay
        compatible with old python versions. 3.8 is the lowest python version
        that is currently supported for this.
        """
        ast.parse(inspect.getsource(_probe), feature_version=(3, 8))

    def test_source_is_a_module_level_function(self):
        """Ensure that the source is not indented, so that it can be executed.

        The probe source is sent as text to the python of a flatpak runtime,
        so it must be a top-level function whose source can be run as it is.
        """
        self.assertTrue(inspect.getsource(_probe).startswith("def _probe():"))

    def test_tags_come_from_the_next_source(self):
        """Ensure that the probe tries one source after the other."""

        class Tags:
            @staticmethod
            def sys_tags():
                return ["py3-none-any"]

        def import_module(name):
            if name == "pip._vendor.packaging.tags":
                return Tags
            raise ImportError(name)

        with patch("importlib.import_module", side_effect=import_module):
            self.assertEqual(_probe()["tags"], ["py3-none-any"])


class FromFlatpakRuntimeTest(unittest.TestCase):
    """Tests for ``PlatformFactory.from_flatpak_runtime``."""

    def read(self, ref="org.gnome.Platform//51", installation=None, **kwargs):
        """Call from_flatpak_runtime, with subprocess.run replaced."""
        with patch("subprocess.run", **kwargs) as run:
            platform = PlatformFactory.from_flatpak_runtime(ref, installation)
        return platform, run

    def test_success(self):
        """Ensure that the platform is built from the facts of the probe."""
        platform, run = self.read(return_value=probe_result())
        self.assertEqual(platform.python_version, ["3", "14", "9"])
        self.assertEqual(platform.python_tags, PROBE_OUTPUT["tags"])
        self.assertEqual(platform.arch, "x86_64")
        self.assertEqual(platform.glibc_version, "2.44")
        self.assertEqual(platform.runtime, "org.gnome.Platform//51")
        self.assertEqual(
            platform.installed_packages, {"jinja2": "3.1.6", "markupsafe": "3.0.2"}
        )
        command = run.call_args.args[0]
        self.assertEqual(command[:2], ["flatpak", "run"])
        self.assertEqual(command[2:4], ["--command=python3", "org.gnome.Platform//51"])
        self.assertEqual(command[4], "-c")
        self.assertIn("def _probe():", command[5])
        self.assertIn("print(json.dumps(_probe()))", command[5])
        self.assertEqual(run.call_args.kwargs["stdin"], subprocess.DEVNULL)

    def test_the_probe_source_runs(self):
        """Ensure that the source sent to the runtime really prints the facts."""
        _, run = self.read(return_value=probe_result())
        script = run.call_args.args[0][5]
        result = subprocess.run(  # noqa: S603
            [sys.executable, "-c", script], capture_output=True, text=True, check=True
        )
        self.assertEqual(json.loads(result.stdout)["implementation"], "CPython")

    def test_installation_options(self):
        """Ensure that the installation is passed on to flatpak."""
        for installation, option in [
            ("user", "--user"),
            ("system", "--system"),
            ("mine", "--installation=mine"),
        ]:
            with self.subTest(installation=installation):
                _, run = self.read(
                    installation=installation, return_value=probe_result()
                )
                self.assertEqual(run.call_args.args[0][2], option)

    def test_runtime_not_installed(self):
        """Ensure that the message of flatpak is shown."""
        with self.assertRaisesRegex(PlatformProbeError, "not installed"):
            self.read(
                return_value=completed(
                    stderr="error: app/org.gnome.Platform/x86_64/99 not installed\n",
                    returncode=1,
                )
            )

    def test_ambiguous_installation_uses_user(self):
        """Ensure that the user installation is tried first if flatpak cannot choose."""
        ambiguous = completed(
            stderr="error: No ref chosen to resolve matches for 'x'\n", returncode=1
        )
        with self.assertLogs("req2flatpak", "WARNING"):
            platform, run = self.read(side_effect=[ambiguous, probe_result()])
        self.assertEqual(platform.arch, "x86_64")
        self.assertEqual(run.call_count, 2)
        self.assertEqual(run.call_args.args[0][2], "--user")

    def test_ambiguous_installation_falls_back_to_system(self):
        """Ensure that the system installation is tried if user does not work."""
        ambiguous = completed(
            stderr="error: Similar installed refs found for 'x', choose one:\n",
            returncode=1,
        )
        not_installed = completed(stderr="error: x not installed\n", returncode=1)
        with self.assertLogs("req2flatpak", "WARNING"):
            _, run = self.read(side_effect=[ambiguous, not_installed, probe_result()])
        self.assertEqual(run.call_args.args[0][2], "--system")

    def test_ambiguous_installation_fails_if_all_fail(self):
        """Ensure that the first error is shown."""
        ambiguous = completed(
            stderr="error: No ref chosen to resolve matches for 'x'\n", returncode=1
        )
        with self.assertRaisesRegex(PlatformProbeError, "No ref chosen"):
            self.read(return_value=ambiguous)

    def test_python_missing(self):
        """Ensure that a runtime without python3 is an error."""
        stderr = "bwrap: execvp python3: No such file or directory\n"
        with self.assertRaisesRegex(PlatformProbeError, "python3"):
            self.read(return_value=completed(stderr=stderr, returncode=1))

    def test_probe_failure_shows_stderr(self):
        """Ensure that the error of the probe is part of the message."""
        with self.assertRaisesRegex(PlatformProbeError, "something broke"):
            self.read(
                return_value=completed(
                    stderr="RuntimeError: something broke\n", returncode=1
                )
            )

    def test_flatpak_missing(self):
        """Ensure that a missing flatpak command is an error."""
        with self.assertRaisesRegex(PlatformProbeError, "'flatpak' command"):
            self.read(side_effect=FileNotFoundError)


class GuessTagsTest(unittest.TestCase):
    """Tests for ``PlatformFactory.guess_tags``."""

    def test_platform_with_tags_is_unchanged(self):
        """Ensure that existing tags are never replaced."""
        platform = Platform(
            python_version=["3", "14", "9"],
            python_tags=["py3-none-any"],
            arch="x86_64",
            glibc_version="2.44",
        )
        self.assertIs(PlatformFactory.guess_tags(platform), platform)

    def test_tags_are_guessed_from_glibc(self):
        """Ensure that the manylinux versions follow the glibc version."""
        platform = Platform(
            python_version=["3", "14", "9"],
            python_tags=[],
            arch="aarch64",
            glibc_version="2.44",
            runtime="x//1",
        )
        guessed = PlatformFactory.guess_tags(platform)
        self.assertIsInstance(guessed.python_tags, list)
        self.assertTrue(guessed.python_tags)
        self.assertEqual(guessed.runtime, "x//1")
        self.assertEqual(platform.python_tags, [])

    def test_without_glibc_the_tags_can_still_be_guessed(self):
        """Ensure that tags are guessed even if the glibc version is unknown."""
        platform = Platform(
            python_version=["3", "14", "9"], python_tags=[], arch="x86_64"
        )
        guessed = PlatformFactory.guess_tags(platform)
        self.assertIsInstance(guessed.python_tags, list)
        self.assertTrue(guessed.python_tags)


if __name__ == "__main__":
    unittest.main(verbosity=2)
