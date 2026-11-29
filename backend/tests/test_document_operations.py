"""Operator safeguards; no database, scanner, storage or network is contacted."""
import ast
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[2]


def maintenance():
    path = ROOT / 'scripts/seller_document_maintenance.py'
    assert path.exists(), 'The guarded maintenance command must exist'
    spec = importlib.util.spec_from_file_location('document_maintenance_tests', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def settings(**changes):
    values = dict(environment='development', prepaid_upi_enabled=False,
        email_provider='disabled', recovery_delivery_enabled=False,
        gst_provider='disabled', image_storage='local',
        document_security=SimpleNamespace(storage='local', ready=lambda: True))
    values.update(changes)
    return SimpleNamespace(**values)


def test_cleanup_requires_explicit_confirmation_and_is_dry_run_by_default():
    module = maintenance()
    with pytest.raises(SystemExit):
        module.parser().parse_args([])
    args = module.parser().parse_args(['--confirm-database', 'whatnot_app_dev'])
    assert (args.apply, args.limit, args.offset) == (False, 20, 0)
    assert module.parser().parse_args(['--confirm-database', 'whatnot_app_dev', '--apply']).apply


@pytest.mark.parametrize('url', [
    'postgresql+psycopg://user@remote:5432/whatnot_app_dev',
    'postgresql+psycopg://user@127.0.0.1:5432/other',
    'postgresql+psycopg://user@127.0.0.1:5433/whatnot_app_dev',
    'postgresql+psycopg://user@127.0.0.1:5432/whatnot_app_dev?options=x',
])
def test_cleanup_rejects_nonapproved_targets(url):
    with pytest.raises(ValueError):
        maintenance().validate_target(settings(), make_url(url), 'whatnot_app_dev')


def test_cleanup_rejects_enabled_providers_or_missing_policy():
    module = maintenance()
    url = make_url('postgresql+psycopg://user@127.0.0.1:5432/whatnot_app_dev')
    module.validate_target(settings(), url, 'whatnot_app_dev')
    for changed in (dict(environment='production'), dict(gst_provider='http'),
                    dict(email_provider='smtp'), dict(prepaid_upi_enabled=True),
                    dict(document_security=SimpleNamespace(storage='local', ready=lambda: False))):
        with pytest.raises(ValueError):
            module.validate_target(settings(**changed), url, 'whatnot_app_dev')


def test_cleanup_passes_only_bounded_page_to_audited_coordinator():
    module = maintenance()
    args = module.parser().parse_args(['--confirm-database', 'whatnot_app_dev', '--offset', '100', '--limit', '7'])
    class Coordinator:
        def cleanup(self, **kwargs):
            assert kwargs == {'apply': False, 'limit': 7, 'offset': 100}
            return {'dry_run': True, 'count': 2, 'next_offset': 200, 'candidates': ['private-id']}
    assert module.run_batch(Coordinator(), args) == dict(dry_run=True, count=2, next_offset=200)
    for flag, value in (('--limit', '101'), ('--limit', '0'), ('--offset', '-1')):
        args = module.parser().parse_args(['--confirm-database', 'whatnot_app_dev', flag, value])
        with pytest.raises(ValueError):
            module.run_batch(Coordinator(), args)


def test_proxy_document_limit_is_exact_and_private_pages_do_not_cache():
    source = (ROOT / 'deploy/nginx/whatnot.conf.template').read_text()
    assert 'client_max_body_size 256k;' in source
    start = source.index('location = /api/v1/sellers/me/documents/upload {')
    block = source[start:source.index('}', start)]
    for expected in ('client_max_body_size 5m;', 'limit_req zone=whatnot_pilot burst=30 nodelay;',
                     'limit_req_status 429;', 'proxy_pass http://127.0.0.1:8000;'):
        assert expected in block
    assert 'seller/business-profile' in source and 'seller/onboarding' in source and 'admin/documents' in source


def test_example_policy_is_empty_and_disabled_and_local_store_ignored():
    source = (ROOT / 'backend/.env.example').read_text()
    config = json.loads(next(line.split('=', 1)[1] for line in source.splitlines()
                             if line.startswith('WHAT_NOT_DOCUMENT_SECURITY=')))
    assert config['collection_enabled'] is False
    assert config['categories'] == config['encryption_keys'] == config['reviewer_assignments'] == {}
    assert config.get('active_key') is None and config.get('retention_policy_reference') is None
    assert 'backend/.private-seller-documents/' in (ROOT / '.gitignore').read_text()


def test_migration_helper_is_syntactically_valid_and_additive():
    path = ROOT / 'scripts/seller_phase7d_database.py'
    assert path.exists(), 'The separate 0023 guarded helper must exist'
    source = path.read_text()
    ast.parse(source)
    assert "EXPECTED_OLD_TABLES = 39" in source
    assert "EXPECTED_POST_TABLES = 45" in source
    assert "'0022'" in source and "'0023'" in source
    assert 'locked_snapshot' in source and 'ACCESS EXCLUSIVE MODE' in source
