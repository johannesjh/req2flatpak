"""Markers (skip decorators) for tests that need external resources."""

import functools
import os
import shutil
import socket
import subprocess
from typing import Any
from unittest import skipIf, skipUnless

# ---------------------------------------------------------------------------
# Internal helpers (not for use in tests)
# ---------------------------------------------------------------------------


@functools.cache
def _pypi_reachable() -> bool:
    """Return True if pypi.org can be reached."""
    try:
        socket.create_connection(("pypi.org", 443), timeout=3).close()
    except OSError:
        return False
    return True


@functools.cache
def _pypi_offline_reason() -> str | None:
    """Return why the live PyPI service is not usable, or None if it is usable.

    PyPI counts as offline if the environment variable ``REQ2FLATPAK_TEST_OFFLINE``
    is set to a true value (``1``, ``true``, ``yes`` or ``on``, in any case),
    or if ``pypi.org:443`` cannot be reached. Other values, including an empty
    string and ``0``, do not force offline mode; then PyPI is probed.
    """
    offline_env_var = "REQ2FLATPAK_TEST_OFFLINE"
    value = os.environ.get(offline_env_var, "").strip().casefold()
    if value in ("1", "true", "yes", "on"):
        return f"The environment variable {offline_env_var} is set to {value!r}."
    if not _pypi_reachable():
        return "pypi.org is not reachable."
    return None


@functools.cache
def _flatpak_runtime_installed(ref: str, installation: str) -> bool:
    """Return True if flatpak is available and the runtime is installed."""
    if not shutil.which("flatpak"):
        return False
    result = subprocess.run(  # noqa: S603
        ["flatpak", "info", f"--{installation}", ref],  # noqa: S607
        stdin=subprocess.DEVNULL,
        capture_output=True,
        check=False,
    )
    return result.returncode == 0


# yaml: the real module, or a falsey stand-in that raises ImportError on use.
try:
    import yaml
except ImportError:

    class _MissingYaml:
        """Internal: falsey stand-in for the optional ``yaml`` module."""

        def __bool__(self) -> bool:
            return False

        def __getattr__(self, name: str) -> Any:
            raise ImportError(
                "Package `pyyaml` (extra `yaml`) has to be installed for this feature."
            )

    yaml: Any = _MissingYaml()


# ---------------------------------------------------------------------------
# Markers (decorators for tests)
# ---------------------------------------------------------------------------

requires_pypi = skipIf(
    _pypi_offline_reason() is not None, f"PyPI is offline: {_pypi_offline_reason()}"
)
"""Skip this test unless the live PyPI service is available.

This method can be applied as decorator to test cases.
It skips a test case execution if (at least) one of the following conditions is met:

1. if PyPi cannot be reached
2. if tests are required to run offline,
   by setting the environment variable ``REQ2FLATPAK_TEST_OFFLINE``
   to a true value (``1``, ``true``, ``yes``, ``on``),
"""

requires_yaml = skipUnless(
    bool(yaml), "Package `pyyaml` (extra `yaml`) has to be installed for this feature."
)
"""
Skip this test unless the optional ``yaml`` module is installed.

This method can be applied as decorator to test cases.
It skips a test case execution if yaml (from the pyyaml package) could not be imported.
"""


def requires_flatpak_runtime(ref: str, installation: str = "user"):
    """
    Skip this test unless flatpak is available and the runtime is installed.

    This method can be applied as decorator to test cases.
    It skips a test case execution if the following conditions are met:

    1. If the flatpak binary is not found, AND:
    2. If the given flatpak runtime reference is not installed.
    """
    return skipUnless(
        _flatpak_runtime_installed(ref, installation),
        f"flatpak or the runtime {ref} ({installation} installation) is not available",
    )
