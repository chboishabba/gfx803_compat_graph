import unittest
from scripts.gfx803_native_source_hashes import *

class SourceHashes(unittest.TestCase):
    def setUp(self):
        pins = {v[0]: {'repo':v[1], 'rev':'a'*40} for v in KEYS.values()}
        pins['PYTORCH_REF']['rev'] = TORCH
        pins['TRITON_REF']['rev'] = TRITON
        self.plan = dict(source_repo='Schaka/rocm-gfx803', source_revision=DONOR, sources=pins)
        self.sdk = {'sources': {k: {'repo':'ROCm/llvm-project','rev':'b'*40} for k in ('llvm','spirv','rocmCmake','systems')}}
        self.rows = inventory(self.plan,self.sdk)
        self.done = {k: dict(v,sha256='0'*52) for k,v in self.rows.items()}
    def test_inventory_modes(self):
        self.assertEqual(len(self.rows),16)
        self.assertIn('--leave-dotGit', command(self.rows['pytorch']))
        self.assertIn('--fetch-submodules', command(self.rows['ort']))
        self.assertNotIn('--fetch-submodules', command(self.rows['systems']))
    def test_cget_inventory_and_eigen_projection(self):
        rows=inventory(self.plan,self.sdk,{'schema':'gfx803.cget-source-candidate.v1','git_sources':{'recipes':{'repo':'ROCm/rocm-recipes','rev':'c'*40}}})
        done={k:dict(v,sha256='0'*52) for k,v in rows.items()}
        self.assertEqual(projection(rows,done)['cgetSourceHashes'],{'recipes':'0'*52})
        self.assertEqual(projection(rows,done)['ortEigen']['eigenRev'],EIGEN)
    def test_wrong_pin(self):
        self.plan['sources']['TRITON_REF']['rev']='c'*40
        with self.assertRaises(ValueError): inventory(self.plan,self.sdk)
    def test_wrong_prefetch(self):
        row=self.rows['pytorch']
        for changes in ({'rev':'c'*40},{'url':'https://example.com/x'},{'leaveDotGit':False},{'fetchSubmodules':False},{'sha256':'fake'}):
            with self.subTest(changes=changes),self.assertRaises(ValueError): result(row,dict(self.done['pytorch'],**changes))
    def test_resume(self):
        prev=dict(schema='gfx803.native-source-hashes.v1',inventory=self.rows,completed={'schaka':self.done['schaka']})
        self.assertEqual(checked_existing(self.rows,prev),prev['completed'])
        with self.assertRaises(ValueError): checked_existing({},prev)
    def test_monotonic_sdk_extension(self):
        prev = dict(schema='gfx803.native-source-hashes.v1', inventory=self.rows,
                    completed=self.done)
        self.sdk['sources']['hipify'] = dict(repo='ROCm/HIPIFY', rev='c'*40)
        self.sdk['sources']['libhipcxx'] = dict(repo='ROCm/libhipcxx', rev='d'*40)
        extended = inventory(self.plan,self.sdk)
        self.assertEqual(len(extended),18)
        self.assertEqual(checked_existing(extended,prev),self.done)
        modified = dict(extended, schaka=dict(extended['schaka'], rev='e'*40))
        with self.assertRaises(ValueError): checked_existing(modified,prev)
        with self.assertRaises(ValueError): checked_existing(extended,dict(prev, completed=dict(self.done, **{'sdk.hipify':dict(extended['sdk.hipify'],sha256='0'*52)})))
    def test_projection(self):
        self.assertEqual(len(projection(self.rows,self.done)['sourceHashes']),10)
        self.assertEqual(len(projection(self.rows,self.done)['sdkSourceHashes']),4)
        self.assertEqual(projection(self.rows,self.done)['tritonLLVM']['rev'],TLLVM)
        self.done.pop('ort')
        with self.assertRaises(ValueError): projection(self.rows,self.done)
    def test_atomic_checkpoint(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'receipt.json'
            atomic_write(p,{'n':1});atomic_write(p,{'n':2})
            self.assertEqual(json.loads(p.read_text()),{'n':2})

if __name__=='__main__': unittest.main()
