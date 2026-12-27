"""Check web setup without network access, system changes or real packages."""

import hashlib
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from tools import install_runtime as setup


class InstallerTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.runtime = self.root / "runtime"
        self.runtime.mkdir()
        self.path = self.runtime / "python313._pth"
        self.path.write_text("python313.zip\n.\n")
        self.enterContext(patch.object(setup, "ROOT", self.root))
        self.urlopen = self.enterContext(patch.object(setup.urllib.request, "urlopen"))
        self.enterContext(redirect_stdout(io.StringIO()))

    def wheel(self, filename="sample/__init__.py", corrupt=False):
        data = io.BytesIO()
        with ZipFile(data, "w") as archive:
            archive.writestr(filename, "answer = 42")
        content = data.getvalue()
        spec = {
            "url": "https://files.pythonhosted.org/packages/sample.whl",
            "sha256": hashlib.sha256(content).hexdigest(),
        }
        (self.root / "windows-wheels.json").write_text(json.dumps({"sample": spec}))
        response = io.BytesIO(content + (b"changed" if corrupt else b""))
        response.headers = {"Content-Length": str(len(content))}
        self.urlopen.return_value = response

    def test_embedded_paths_and_modules(self):
        self.wheel()
        setup.install()
        module = self.runtime / "packages/sample/__init__.py"
        self.assertEqual(module.read_text(), "answer = 42")
        self.assertEqual(
            self.path.read_text().splitlines(), ["python313.zip", ".", "packages", ".."]
        )

    def test_modified_download_is_never_extracted(self):
        self.wheel(corrupt=True)
        with self.assertRaisesRegex(ValueError, "checksum mismatch"):
            setup.install()
        self.assertFalse(any((self.runtime / "packages").iterdir()))
        self.assertNotIn("packages", self.path.read_text())

    def test_invalid_archive_path(self):
        self.wheel("../other.py")
        with self.assertRaisesRegex(ValueError, "Unsupported wheel"):
            setup.install()
        self.assertFalse((self.runtime / "other.py").exists())

    def test_unexpected_host_rejected_before_download(self):
        with self.assertRaisesRegex(ValueError, "host"):
            setup.fetch(
                {"url": "https://example.org/packages/file.whl"},
                self.root / "archive.zip",
            )
        self.urlopen.assert_not_called()
