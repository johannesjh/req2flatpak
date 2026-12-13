"""Tests to protect the code examples in the commandline guide.

The documentation in the commandline guide (see ``cli.rst``) includes verbatim
code snippets from the test cases of this module, and from ``README.rst`` (see ``readme_snippet``). The snippets to be included are
marked with start and end markers such as ``docs_cli_<name>_start`` and ``docs_cli_<name>_end``.

The test cases make sure that the code snippets in the documentation keep working
instead of going stale.

Implementation details:

- The tests run offline using mocked PyPI responses.
- The tests use a temporary directory.
  The files they create and edit are discarded after test execution.
- Shell commands that invoke req2flatpak are replaced by in-process execution of req2flatpak.
- ``req2flatpak --platform-info REF`` calls flatpak internally.
  That call is replaced with a mocked response, so flatpak is never executed.
- Other commands, such as ``sed``, are executed for real,
  on the files in the temporary directory. This needs GNU ``sed``.
"""

import json
import shlex
import subprocess
import tempfile
import unittest
from contextlib import ExitStack, chdir
from pathlib import Path
from unittest.mock import patch

from req2flatpak import PypiClient

from . import test_cli
from .test_docs_api import pypi_response, readme_snippet

PLATFORM_INFO_FIXTURE = Path(__file__).parent / (
    "org.gnome.Platform-51-x86_64.platforminfo.json"
)


def run_snippet(snippet: str) -> str:
    """Run a documented shell snippet, return the stdout of its last ``req2flatpak``.

    This is a helper function to allow running and testing shell commands
    from the documentation in the test cases here.

    The snippet has one plain command per line (or several, joined by a trailing backslash).
    Pipes and redirections or other advanced shell features are not supported.
    ``req2flatpak`` runs in-process, other commands (e.g. ``sed``) run for real.
    """
    stdout = ""
    for line in snippet.replace("\\\n", " ").splitlines():
        args = shlex.split(line, comments=True)
        if not args:
            continue
        if args[0] == "req2flatpak":
            code, stdout, stderr = test_cli.run_cli(*args[1:])
            assert code == 0, stderr  # noqa: S101
        else:
            subprocess.run(args, check=True)  # noqa: S603
    return stdout


class CliDocsTest(unittest.TestCase):
    """Documentation test to make sure the code snippets in cli.rst keep working."""

    def setUp(self):
        """Work in a temporary directory, with made-up requirements and PyPI responses."""
        stack = ExitStack()
        self.addCleanup(stack.close)
        tmp = stack.enter_context(tempfile.TemporaryDirectory())
        stack.enter_context(chdir(tmp))
        responses = {
            f"https://pypi.org/pypi/{package}/{version}/json": pypi_response(
                [f"{package}-{version}-py3-none-any.whl"]
            )
            for package, version in [
                ("requests", "2.28.1"),
                ("jinja2", "3.1.6"),
                ("markupsafe", "3.0.4"),
            ]
        }
        stack.enter_context(
            patch.object(
                PypiClient, "_query_from_pypi", side_effect=responses.__getitem__
            )
        )
        Path("requirements.txt").write_text(
            "requests==2.28.1\njinja2==3.1.6\nmarkupsafe==3.0.4\n", encoding="utf-8"
        )

    def write_platform_info_files(self):
        """Create the platform info files that the examples refer to."""
        x86_64 = PLATFORM_INFO_FIXTURE.read_text(encoding="utf-8")
        Path("org.gnome.Platform-51-x86_64.platforminfo.json").write_text(x86_64)
        Path("org.gnome.Platform-51-aarch64.platforminfo.json").write_text(
            x86_64.replace("x86_64", "aarch64")
        )

    def test_platform_info(self):
        """Record a platform info file; its documented content matches the real one."""
        snippet = readme_snippet("cli_platform_info")
        with patch(
            "subprocess.run",
            return_value=test_cli.PlatformInfoTest.canned_flatpak_result,
        ):
            run_snippet(snippet)
        recorded = json.loads(
            Path("org.gnome.Platform-51-x86_64.platforminfo.json").read_text()
        )

        documented = """
        # docs_cli_platform_info_file_start
        {
          "python_version": ["3", "14", "9"],
          "python_tags": [
            "cp314-cp314-manylinux_2_44_x86_64",
            "py3-none-any",
            "..."
          ],
          "arch": "x86_64",
          "glibc_version": "2.44",
          "runtime": "org.gnome.Platform/x86_64/51",
          "installed_packages": {"jinja2": "3.1.6"}
        }
        # docs_cli_platform_info_file_end
        """
        documented = json.loads(
            "".join(
                line
                for line in documented.splitlines()
                if not line.strip().startswith("#")
            )
        )
        documented["python_tags"].remove("...")
        self.assertEqual(recorded, documented)

    def test_readme_example(self):
        """Run the commandline example from the README: record the platform, generate the module."""
        with patch(
            "subprocess.run",
            return_value=test_cli.PlatformInfoTest.canned_flatpak_result,
        ):
            run_snippet(readme_snippet("cli_platform_info"))
        self.assertTrue(
            Path("org.gnome.Platform-51-aarch64.platforminfo.json").exists()
        )
        run_snippet(readme_snippet("cli_generate"))
        build_module = json.loads(Path("python3-packages.json").read_text())
        self.assertIn("requests", build_module["build-commands"][0])

    def test_skip_packages(self):
        """Skip packages when generating the build module."""
        self.write_platform_info_files()
        snippet = """
        # docs_cli_skip_start
        sed -i -E '/^(jinja2|markupsafe)==/Id' requirements.txt
        req2flatpak -r requirements.txt -t org.gnome.Platform-51-x86_64.platforminfo.json
        # docs_cli_skip_end
        """
        build_module = run_snippet(snippet)
        self.assertIn("requests", build_module)
        self.assertNotIn("jinja2", build_module)
        self.assertNotIn("markupsafe", build_module.casefold())

    def test_pip_options(self):
        """Add pip options by post-processing the build module."""
        self.write_platform_info_files()
        snippet = """
        # docs_cli_pip_options_start
        req2flatpak -r requirements.txt -t org.gnome.Platform-51-x86_64.platforminfo.json -o python3-packages.json
        sed -i 's/pip3 install/pip3 install --no-warn-script-location/' python3-packages.json
        # docs_cli_pip_options_end
        """
        run_snippet(snippet)
        build_module = json.loads(Path("python3-packages.json").read_text())
        self.assertIn("--no-warn-script-location", build_module["build-commands"][0])
