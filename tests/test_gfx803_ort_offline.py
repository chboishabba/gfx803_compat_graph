import hashlib
import tempfile
import unittest
from pathlib import Path
from scripts.gfx803_ort_offline import bind, blob, mirror_path

class OrtOffline(unittest.TestCase):
    def test_bind_preserves_original_hashes_and_fails_closed(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            url='https://github.com/example/dep/archive/v1.zip'
            sha=hashlib.sha1(b'archive').hexdigest()
            rows=[dict(name='dep',url=url,sha1=sha),dict(name='optional',url=url+'2',sha1=sha)]
            raw=('# comment\n'+'\n'.join(';'.join(x[k] for k in ('name','url','sha1')) for x in rows)+'\n').encode()
            inv=dict(git_blob=blob(raw),entries=rows)
            archive=mirror_path(root,url);archive.parent.mkdir(parents=True);archive.write_bytes(b'archive')
            result=bind(raw,inv,root,['dep'])
            self.assertIn(f'dep;{archive};{sha}',result)
            self.assertIn(f'optional;{mirror_path(root,url+"2")};{sha}',result)
            self.assertNotIn('https://',result)
            with self.assertRaises(ValueError): bind(raw,inv,root,['optional'])
            with self.assertRaises(ValueError): bind(raw+b'\n',inv,root,['dep'])
            archive.write_bytes(b'bad')
            with self.assertRaises(ValueError): bind(raw,inv,root,['dep'])
    def test_path_refusal(self):
        for u in ('http://example.com/foo','https://example.com/../bad','https://example.com/foo?x=1'):
            with self.assertRaises(ValueError): mirror_path(Path('/tmp'),u)

if __name__=='__main__': unittest.main()
