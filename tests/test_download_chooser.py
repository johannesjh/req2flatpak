"""Automated tests for :class:req2flatpak.DownloadChooser."""

import unittest

from req2flatpak import Download, DownloadChooser, PlatformFactory, Release


class WheelTest(unittest.TestCase):
    """Test :meth:`DownloadChooser.wheel`."""

    def test_chooses_wheel_of_the_target_architecture(self):
        """Ensure that the wheel matching the architecture of the platform is chosen."""
        filenames = [
            "foo-1.0-cp312-cp312-manylinux_2_17_x86_64.whl",
            "foo-1.0-cp312-cp312-manylinux_2_17_aarch64.whl",
        ]
        release = Release(
            package="foo",
            version="1.0",
            downloads=[
                Download(
                    package="foo",
                    version="1.0",
                    filename=filename,
                    url=f"https://example.org/{filename}",
                    sha256="0" * 64,
                )
                for filename in filenames
            ],
        )
        platform = PlatformFactory.from_string("cp312-aarch64")
        if platform is None:
            self.fail("Invalid platform.")
        wheel = DownloadChooser.wheel(release, platform)
        if wheel is None:
            self.fail("No wheel was chosen.")
        self.assertEqual(wheel.arch, "aarch64")


class SdistTest(unittest.TestCase):
    """Test :meth:`DownloadChooser.sdist`."""

    def test_returns_none_without_source_package(self):
        """Ensure that DownloadChooser.sdist returns None if there is no sdist."""
        release = Release(
            package="foo",
            version="1.0",
            downloads=[
                Download(
                    package="foo",
                    version="1.0",
                    filename="foo-1.0-py3-none-any.whl",
                    url="https://example.org/foo-1.0-py3-none-any.whl",
                    sha256="0" * 64,
                )
            ],
        )
        self.assertIsNone(DownloadChooser.sdist(release))
