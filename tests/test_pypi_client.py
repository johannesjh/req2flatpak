"""Automated tests for :class:req2flatpak.PypiClient."""

import contextlib
import unittest
from pathlib import Path
from unittest.mock import patch

from req2flatpak import PypiClient, Release, Requirement, RequirementsParser


class ExampleUsageTest(unittest.TestCase):
    """Test to ensure that code examples in the documentation keep working."""

    requirements = RequirementsParser.parse_string("requests == 2.28.1")

    def setUp(self):
        """Create a fresh cache for each test."""
        self.cache = {
            "https://pypi.org/pypi/requests/2.28.1/json": (
                Path(__file__).parent / "test_pypi_client_requests2.28.1.json"
            ).read_text(encoding="utf-8")
        }

    def example_usage(self, requirements: list[Requirement]) -> list[Release]:
        """Demonstrates how to use PypiClient."""
        # example_usage1_start
        releases = PypiClient.get_releases(requirements)
        # example_usage1_end
        return releases

    def example_usage_with_caching(
        self, requirements: list[Requirement]
    ) -> list[Release]:
        """Demonstrates how to use caching when querying pypi."""
        # pylint: disable=import-outside-toplevel
        # example_usage2_start
        import shelve

        with shelve.open("pypi_cache.tmp") as cache:
            PypiClient.cache = cache
            releases = PypiClient.get_releases(requirements)
        # example_usage2_end
        return releases

    def test_example_usage(self):
        """Ensures that example_usage keeps working."""
        with patch.object(PypiClient, "cache", self.cache):
            releases = self.example_usage(self.requirements)
        self.assertEqual(len(releases), 1)
        self.assertEqual(releases[0].package, "requests")

    def test_example_usage_with_caching(self):
        """Ensures that example_usage keeps working."""

        # prepare mocked cache
        def mocked_shelve_open(*_, **__):
            """Mock ``shelve.open`` by returning a simple dict to be used as cache."""
            return contextlib.nullcontext(enter_result=self.cache)

        # test with caching
        with (
            patch("shelve.open", new=mocked_shelve_open),
            patch.object(PypiClient, "cache", {}),
        ):
            releases = self.example_usage_with_caching(self.requirements)
            self.assertEqual(len(releases), 1)
            self.assertEqual(releases[0].package, "requests")
