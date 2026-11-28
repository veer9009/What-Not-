import pytest
from app.core.config import Settings
from app.services.gst import gst_checksum, normalize_gstin, verify_gst, GstResult

def number():return '27ABCDE1234F1Z'+gst_checksum('27ABCDE1234F1Z')

def test_gstin_normalization_and_checksum():
    assert normalize_gstin(number().lower())==number()
    with pytest.raises(ValueError):normalize_gstin(number()[:-1]+('0' if number()[-1]!='0' else '1'))
    with pytest.raises(ValueError):normalize_gstin('27ABC')

def test_missing_provider_is_unavailable_not_verified():
    result=verify_gst(number(),Settings(_env_file=None))
    assert result.status=='UNAVAILABLE' and result.source!='LIVE'

def test_test_adapter_cannot_run_in_development_or_production():
    with pytest.raises(ValueError):Settings(_env_file=None,gst_provider='test',environment='development')
    result=verify_gst(number(),Settings(_env_file=None,gst_provider='test',environment='test'))
    assert result.status=='TEST_ACTIVE' and result.source=='TEST'

def test_only_adapter_result_can_establish_live_active_registration():
    class FakeLive:
        def verify(self,gstin):return GstResult(status='ACTIVE',source='LIVE',registered_name='Synthetic registry name')
    assert verify_gst(number(),Settings(_env_file=None),adapter=FakeLive()).status=='ACTIVE'

def test_provider_failure_is_sanitized():
    class Broken:
        def verify(self,gstin):raise RuntimeError('secret provider payload')
    result=verify_gst(number(),Settings(_env_file=None),adapter=Broken())
    assert result.status=='UNAVAILABLE' and 'secret' not in result.model_dump_json()

@pytest.mark.parametrize("state",["00","39","98"])
def test_valid_checksum_cannot_hide_invalid_state(state):
    prefix=state+"ABCDE1234F1Z"
    with pytest.raises(ValueError):normalize_gstin(prefix+gst_checksum(prefix))
