"""Automated tests for filtering requirements."""

import unittest

from req2flatpak import Platform, Requirement, RequirementsFilter


class RequirementsFilterTest(unittest.TestCase):
    """Tests for RequirementsFilter."""

    def setUp(self):
        """Create a platform with some installed packages."""
        self.platform = Platform(
            python_version=["3", "14"],
            python_tags=[],
            installed_packages={
                "jinja2": "3.1.6",
                "MarkupSafe": "3.0.1",
                "foo": "1.0.0",
                "jinja2-extra": "bad version",
            },
        )

    def test_is_installed(self):
        """Ensure that name is normalized and version must be equal."""
        for requirement, expected in [
            (Requirement("Jinja2", "3.1.6"), True),
            (Requirement("jinja2", "3.1.7"), False),
            (Requirement("MarkupSafe", "3.0.2"), False),
            (Requirement("foo", "1.0"), True),
            (Requirement("jinja2-extra", "1.0"), False),
            (Requirement("jinja2-extra", "bad version"), True),
            (Requirement("unknown", "1.0"), False),
        ]:
            with self.subTest(requirement=requirement):
                self.assertEqual(
                    RequirementsFilter.is_installed(requirement, self.platform),
                    expected,
                )

    def test_is_installed_omit_installed_packages(self):
        """Ensure that nothing is installed on a platform without package info."""
        platform = Platform(python_version=["3", "14"], python_tags=[])
        self.assertFalse(
            RequirementsFilter.is_installed(Requirement("foo", "1.0"), platform)
        )

    def test_omit_installed(self):
        """Ensure that only requirements in the same version are removed."""
        requirements = [
            Requirement("Jinja2", "3.1.6"),
            Requirement("MarkupSafe", "3.0.2"),
            Requirement("jinja2-extra", "1.0"),
            Requirement("foo", "1.0"),
        ]
        self.assertEqual(
            RequirementsFilter.omit_installed(requirements, self.platform),
            [Requirement("MarkupSafe", "3.0.2"), Requirement("jinja2-extra", "1.0")],
        )
        self.assertEqual(len(requirements), 4)
