import unittest
import json
import sys
import tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"companion/reflect-and-evolve/scripts"))
from journal import save

class Journal(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)
        self.r = dict(week="2025-W04",scope="练习", evidence="两次漏单位",exception="未知",previous="无",trial="核对单位",check="返工次数",decision="试行")

    def test_roundtrip(self):
        self.assertEqual(json.loads(save(self.r,self.root).read_text(encoding="utf8")),self.r)

    def test_duplicate(self):
        p=save(self.r,self.root)
        before=p.read_bytes()
        with self.assertRaises(FileExistsError):
            save(dict(self.r,trial="修改"),self.root)
        self.assertEqual(before,p.read_bytes())

    def test_reject(self):
        for patch in [dict(week="../bad"),dict(week="2025-W54"),dict(raw="text"),dict(check="未知"),dict(scope="x"*361),dict(decision="自动生效"),dict(previous=None)]:
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                save(dict(self.r,**patch),self.root)
        self.assertFalse(list(self.root.iterdir()))
