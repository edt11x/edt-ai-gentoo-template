#!/usr/bin/env python3
# test_bootstrap.py - Unit test suite to validate configuration files and CLI parsing

import os
import subprocess
import unittest
import shlex

class TestGentooMinimalSetup(unittest.TestCase):

    def setUp(self):
        self.workspace_dir = os.path.dirname(os.path.abspath(__file__))
        self.bootstrap_script = os.path.join(self.workspace_dir, "bootstrap_gentoo_minimal.sh")
        self.make_conf = os.path.join(self.workspace_dir, "make.conf")
        self.package_use = os.path.join(self.workspace_dir, "package.use")
        self.package_keywords = os.path.join(self.workspace_dir, "package.accept_keywords")
        self.repos_conf = os.path.join(self.workspace_dir, "repos.conf")

    def test_bootstrap_script_syntax(self):
        """Verify the bootstrap shell script has valid bash syntax."""
        self.assertTrue(os.path.exists(self.bootstrap_script), "bootstrap_gentoo_minimal.sh is missing")
        result = subprocess.run(["bash", "-n", self.bootstrap_script], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, f"Bash syntax check failed:\n{result.stderr}")

    def test_make_conf_syntax(self):
        """Verify make.conf exists and has correct assignments."""
        self.assertTrue(os.path.exists(self.make_conf), "make.conf is missing")
        with open(self.make_conf, "r") as f:
            content = f.read()
        # Basic check that key variables are defined
        self.assertIn("COMMON_FLAGS=", content)
        self.assertIn("USE=", content)
        self.assertIn("ACCEPT_KEYWORDS=", content)

    def test_package_use_syntax(self):
        """Verify package.use exists and follows the package/category format."""
        self.assertTrue(os.path.exists(self.package_use), "package.use is missing")
        with open(self.package_use, "r") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                # Ensure each rule has a package/category and at least one USE flag
                parts = line.split()
                self.assertGreaterEqual(len(parts), 2, f"Invalid package.use line: {line}")
                self.assertIn("/", parts[0], f"Package name must contain category: {parts[0]}")

    def test_package_keywords_syntax(self):
        """Verify package.accept_keywords exists and has valid layout."""
        self.assertTrue(os.path.exists(self.package_keywords), "package.accept_keywords is missing")
        with open(self.package_keywords, "r") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                parts = line.split()
                self.assertEqual(len(parts), 2, f"Invalid accept_keywords line: {line}")
                self.assertIn("/", parts[0], f"Package name must contain category: {parts[0]}")
                self.assertEqual(parts[1], "~amd64", f"Unexpected keyword: {parts[1]}")

    def test_repos_conf_syntax(self):
        """Verify repos.conf has valid ini-like structure with gentoo and qubes sections."""
        self.assertTrue(os.path.exists(self.repos_conf), "repos.conf is missing")
        with open(self.repos_conf, "r") as f:
            content = f.read()
        self.assertIn("[gentoo]", content)
        self.assertIn("[qubes-gentoo]", content)
        self.assertIn("sync-uri =", content)

    def test_bootstrap_help_output(self):
        """Verify bootstrap_gentoo_minimal.sh prints help documentation when invoked with --help."""
        result = subprocess.run([self.bootstrap_script, "--help"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertIn("Usage:", result.stdout)
        self.assertIn("Options:", result.stdout)
        self.assertIn("-r, --release", result.stdout)

if __name__ == "__main__":
    unittest.main()
