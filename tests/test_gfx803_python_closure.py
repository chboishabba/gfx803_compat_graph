import unittest
from scripts.gfx803_python_closure import audit, parse

class PythonClosure(unittest.TestCase):
    def setUp(self):
        self.rows = {'vllm':dict(version='0.29.0+gfx803', requirements=['common[api]>=1', 'amd-quark==1', 'numpy>=1']), 'common':dict(version='1.1', requirements=['leaf>=2; extra == "api"']), 'leaf':dict(version='2', requirements=[]), 'numpy':dict(version='2', requirements=[])}
        self.common = parse(b'common[api]>=1\nnumpy\n')
        self.rocm = parse(b'-r common.txt\namd-quark==1\n', True)
    def run_audit(self):
        return audit(self.rows,self.common,self.rocm,roots=('vllm',))
    def test_exact_scope(self):
        x=self.run_audit(); self.assertEqual(x['original_rocm_only_omissions'],['amd-quark==1']); self.assertIn('leaf',x['distributions']); self.assertFalse(x['release_admitted'])
    def test_transitive_extra_missing(self):
        self.rows.pop('leaf')
        with self.assertRaises(ValueError): self.run_audit()
    def test_wrong_version(self):
        self.rows['leaf']['version']='1'
        with self.assertRaises(ValueError): self.run_audit()
    def test_unlisted_omission(self):
        self.rows['vllm']['requirements'].append('missing==1')
        with self.assertRaises(ValueError): self.run_audit()
    def test_other_consumer_cannot_omit(self):
        self.rows['leaf']['requirements'].append('amd-quark==1')
        with self.assertRaises(ValueError): self.run_audit()
    def test_exact_spec_not_name(self):
        self.rows['vllm']['requirements'][1]='amd-quark==2'
        with self.assertRaises(ValueError): self.run_audit()
    def test_common_wins(self):
        self.common.append(parse(b'amd-quark==1')[0])
        with self.assertRaises(ValueError): self.run_audit()
    def test_directive_refusal(self):
        with self.assertRaises(ValueError): parse(b'-r other.txt', True)
        with self.assertRaises(ValueError): parse(b'a @ https://example.com/a.whl')

if __name__=='__main__': unittest.main()
