"""CPU-only provenance guards for reviewed-build input selection."""
import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import gfx803_topk_reviewed_build as b
from gfx803_component_graph import PIN_SOURCES

class ReviewedBuild(unittest.TestCase):
    def fixture(self):
        pins={k:"1"*40 for k in PIN_SOURCES}
        pins["PYTORCH_REF"]=b.TORCH_REV
        stamped=" ".join(k+"="+v for k,v in pins.items())
        manifest=dict(image_ref=b.IMAGE,upstream_revision=b.SOURCE_REV,
            provenance={"published_component_pins":stamped})
        return manifest,pins,stamped
    def test_pins(self):
        m,pins,s=self.fixture()
        base="docker.io/rocm/dev-ubuntu-26.04@sha256:"+"a"*64
        mig="ghcr.io/schaka/rocm-migraphx-builder@sha256:"+"b"*64
        self.assertEqual(b.pin_inputs(m,base,mig),(s,pins))
        with self.assertRaises(ValueError):b.pin_inputs(m,base,"ghcr.io/schaka/rocm-migraphx-builder:latest")
        q={"Digest":mig.split("@")[1],"Labels":{"io.rocm.gfx803.source-rev":b.SOURCE_REV,
            "io.rocm.gfx803.line":"rocm10.1","io.rocm.gfx803.stage":"migraphx","io.rocm.gfx803.pins":s}}
        b.validate_mig(q,mig,pins)
        with self.assertRaises(ValueError):b.validate_mig(dict(q,Digest="wrong"),mig,pins)
    def test_bake(self):
        m,pins,s=self.fixture()
        base="base";mig="mig";out=Path("/tmp/wheels")
        t=dict(dockerfile="docker/pytorch.Dockerfile",target="wheels",contexts={
            "migraphx":"docker-image://"+mig,"python-base":"target:python-base"},
            args=dict(ROCM_ARCH="gfx803",PYTORCH_SHA=b.TORCH_REV,TENSOR_TOPK_OPT_LEVEL="-O0",
                GFX803_SOURCE_REV=b.REVIEW,GFX803_LINE="rocm10.1",GFX803_PINS=s),
            output=[{"type":"local","dest":str(out)}])
        t["no-cache"]=True
        q={"target":{"pytorch-wheels":t,"python-base":{"args":{"BASE_IMAGE":base}}}}
        b.verify_bake(q,base,mig,s,out)
        t["args"]["TENSOR_TOPK_OPT_LEVEL"]="-O3"
        with self.assertRaises(ValueError):b.verify_bake(q,base,mig,s,out)
