"""Sphinx Configuration File."""

# pylint: disable=invalid-name

import importlib.metadata
import pathlib
import sys

# make the test helpers importable, development.rst documents tests/markers.py
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

# =============================================================================
# Project information
# see https://www.sphinx-doc.org/en/master/usage/configuration.html#project-information
# =============================================================================

project = "req2flatpak"
copyright = "2022-2024, johannesjh"  # pylint: disable=redefined-builtin
author = "johannesjh"
release = importlib.metadata.version("req2flatpak")

# =============================================================================
# General configuration
# see https://www.sphinx-doc.org/en/master/usage/configuration.html#general-configuration
# =============================================================================

extensions = []

# automatically generated api docs
extensions += ["sphinx.ext.autodoc"]

# automatically generated argparse commandline docs
extensions += ["sphinxarg.ext"]

templates_path = ["_templates"]
exclude_patterns = []

# =============================================================================
# Options for HTML output
# https://www.sphinx-doc.org/en/master/usage/configuration.html#options-for-html-output
# =============================================================================

html_theme = "sphinx_rtd_theme"

# Sphinx keeps leading and trailing blank lines of python code blocks by default,
# which would show an empty line in the examples included from README.rst.
highlight_options = {"python": {"stripnl": True}}
