import hashlib,os,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import gfx803_memory_runtime as rt

class Runtime(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.paths={k:Path(self.tmp.name)/(k+".1") for k in rt.FAMILIES}
        for k,p in self.paths.items():p.write_bytes(k.encode())
    def lines(self):
        out=[]
        for p in self.paths.values():
            st=p.stat()
            line=f"1000-2000 r--p 00000000 {os.major(st.st_dev):x}:{os.minor(st.st_dev):x} {st.st_ino} {p}"
            out.extend([line,line])
        return out
    def test_hash_once_per_path(self):
        with patch.object(rt,"file_identity",wraps=rt.file_identity) as h:
            actual=rt.mapped_identity(self.lines())
            self.assertEqual(h.call_count,3)
        rt.verify_expected(actual,rt.manifest(self.paths))
    def test_changed_mapping_inode(self):
        lines=self.lines();parts=lines[1].split(None,5);parts[4]="0";lines[1]=" ".join(parts)
        with self.assertRaises(ValueError):rt.mapped_identity(lines)
    def test_changed_after_hash(self):
        lines=self.lines();real=rt.file_identity
        def change(path):
            ident=real(path);Path(path).write_bytes(b"changed");return ident
        with patch.object(rt,"file_identity",side_effect=change):
            with self.assertRaises(ValueError):rt.mapped_identity(lines)
    def test_deleted_mapping(self):
        lines=self.lines();lines[1]+=" (deleted)"
        with self.assertRaises(ValueError):rt.mapped_identity(lines)
    def test_manifest(self):
        self.assertEqual(rt.manifest(self.paths),{k:hashlib.sha256(k.encode()).hexdigest() for k in rt.FAMILIES})
    def test_wrong_family(self):
        paths=dict(self.paths);paths[rt.FAMILIES[0]]=paths[rt.FAMILIES[1]]
        with self.assertRaises(ValueError):rt.manifest(paths)
