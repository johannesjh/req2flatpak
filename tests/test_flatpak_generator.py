"""Automated tests for :class:req2flatpak.FlatpakGenerator."""

import unittest

from req2flatpak import Download, FlatpakGenerator, Requirement


class MissingDownloadGeneratorTest(unittest.TestCase):
    """Test the handling of missing downloads."""

    def setUp(self):
        """Create fresh data for each test."""
        self.requirements = [Requirement(package="requests", version="2.28.1")]
        self.downloads = {
            Download(
                package="requests",
                version="2.28.1",
                filename="requests-2.28.1-py3-none-any.whl",
                url="https://example.org/requests-2.28.1-py3-none-any.whl",
                sha256="0" * 64,
            )
        }

    def test_missing_download_raises_value_error(self):
        """Verify that a missing download gives a clear error instead of a TypeError."""
        for downloads in ({None}, {None, *self.downloads}):
            with self.subTest(downloads=downloads), self.assertRaises(ValueError):
                FlatpakGenerator.build_module(self.requirements, downloads)  # ty: ignore[invalid-argument-type]

    def test_default_template_can_be_overridden(self):
        """Ensure that a subclass or an assignment changes the default template."""

        class Custom(FlatpakGenerator):
            default_pip_install_template = "custom "

        self.assertTrue(
            Custom.build_module([], [])["build-commands"][0].startswith("custom ")
        )
        original = FlatpakGenerator.default_pip_install_template
        FlatpakGenerator.default_pip_install_template = "changed "
        try:
            command = FlatpakGenerator.build_module([], [])["build-commands"][0]
        finally:
            FlatpakGenerator.default_pip_install_template = original
        self.assertTrue(command.startswith("changed "))

    def test_default_template_is_used_without_argument(self):
        """Ensure that the default template is used if no template is passed."""
        build_module = FlatpakGenerator.build_module([], [])
        self.assertTrue(
            build_module["build-commands"][0].startswith(
                FlatpakGenerator.default_pip_install_template
            )
        )
