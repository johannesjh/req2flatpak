"""Automated tests for :class:req2flatpak.DownloadChooser."""

import unittest

from req2flatpak import Download, DownloadChooser, Release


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
