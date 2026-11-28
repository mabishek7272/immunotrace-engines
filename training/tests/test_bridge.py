import numpy as np
import pytest
from immunotrace import generate_batch, preprocess

@pytest.mark.parametrize('rev',['A','B'])
def test_shapes_determinism(rev):
    a=generate_batch(4,20261125,{'rev':rev})
    b=generate_batch(4,20261125,{'rev':rev})
    for key,shape in [('zone1_ec',(4,4)),('stage1_abs',(4,25)),('stage1_fluor',(4,3)),('stage2_sers_raw',(4,18,256)),('ground_truth',(4,22))]:
        assert a[key].shape==shape
        assert a[key].dtype==np.float32
        assert a[key].flags.c_contiguous
        np.testing.assert_array_equal(a[key],b[key])
    assert not a['valid_mask'][:,6].any()
    assert not a['metadata']['fixture_calibration']
    p=preprocess(a,rev)
    assert p['baseline_conc'].shape==(4,22)
    assert p['qc_mask'].dtype==np.uint32
    assert not p['analyte_valid_mask'][:,6].any()
    assert np.isfinite(p['baseline_conc']).all()

def test_invalid_revision():
    with pytest.raises(ValueError): generate_batch(2,1,{'rev':'C'})
