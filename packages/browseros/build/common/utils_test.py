#!/usr/bin/env python3
"""Unit tests for build/common/utils.py helpers."""

import platform
import unittest
from unittest import mock

from build.common import utils


class GetPlatformArchTest(unittest.TestCase):
    """Verify get_platform_arch returns the host's native arch per platform.

    Critical on Windows: prior to the ARM fix, this returned "x64"
    unconditionally, so a Windows ARM64 laptop defaulting to no --arch
    silently built x86_64 (forcing the x64 MSVC component and x64
    emulation). The function must now consult platform.machine() on
    Windows just like Linux/macOS do.
    """

    def test_windows_arm64_host_returns_arm64(self) -> None:
        with mock.patch.object(utils, "IS_WINDOWS", return_value=True), \
             mock.patch.object(utils, "IS_MACOS", return_value=False), \
             mock.patch.object(utils, "IS_LINUX", return_value=False), \
             mock.patch.object(platform, "machine", return_value="ARM64"):
            self.assertEqual(utils.get_platform_arch(), "arm64")

    def test_windows_amd64_host_returns_x64(self) -> None:
        with mock.patch.object(utils, "IS_WINDOWS", return_value=True), \
             mock.patch.object(utils, "IS_MACOS", return_value=False), \
             mock.patch.object(utils, "IS_LINUX", return_value=False), \
             mock.patch.object(platform, "machine", return_value="AMD64"):
            self.assertEqual(utils.get_platform_arch(), "x64")

    def test_macos_arm64_returns_arm64(self) -> None:
        with mock.patch.object(utils, "IS_WINDOWS", return_value=False), \
             mock.patch.object(utils, "IS_MACOS", return_value=True), \
             mock.patch.object(utils, "IS_LINUX", return_value=False), \
             mock.patch.object(platform, "machine", return_value="arm64"):
            self.assertEqual(utils.get_platform_arch(), "arm64")

    def test_macos_x86_64_returns_x64(self) -> None:
        with mock.patch.object(utils, "IS_WINDOWS", return_value=False), \
             mock.patch.object(utils, "IS_MACOS", return_value=True), \
             mock.patch.object(utils, "IS_LINUX", return_value=False), \
             mock.patch.object(platform, "machine", return_value="x86_64"):
            self.assertEqual(utils.get_platform_arch(), "x64")

    def test_linux_aarch64_returns_arm64(self) -> None:
        with mock.patch.object(utils, "IS_WINDOWS", return_value=False), \
             mock.patch.object(utils, "IS_MACOS", return_value=False), \
             mock.patch.object(utils, "IS_LINUX", return_value=True), \
             mock.patch.object(platform, "machine", return_value="aarch64"):
            self.assertEqual(utils.get_platform_arch(), "arm64")

    def test_linux_x86_64_returns_x64(self) -> None:
        with mock.patch.object(utils, "IS_WINDOWS", return_value=False), \
             mock.patch.object(utils, "IS_MACOS", return_value=False), \
             mock.patch.object(utils, "IS_LINUX", return_value=True), \
             mock.patch.object(platform, "machine", return_value="x86_64"):
            self.assertEqual(utils.get_platform_arch(), "x64")

    def test_unknown_platform_returns_x64(self) -> None:
        with mock.patch.object(utils, "IS_WINDOWS", return_value=False), \
             mock.patch.object(utils, "IS_MACOS", return_value=False), \
             mock.patch.object(utils, "IS_LINUX", return_value=False):
            self.assertEqual(utils.get_platform_arch(), "x64")


if __name__ == "__main__":
    unittest.main()