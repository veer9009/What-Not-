from pathlib import Path
import re

def test_sensitive_authentication_html_is_no_store_without_losing_security_headers():
    template=(Path(__file__).resolve().parents[2]/'deploy/nginx/whatnot.conf.template').read_text()
    assert 'map $request_uri $whatnot_auth_cache_control' in template
    assert 'add_header Cache-Control $whatnot_auth_cache_control always;' in template
    assert 'add_header X-Frame-Options DENY always;' in template
    rule=re.search(r'~(\^/[^ ]+) "no-store";',template).group(1)
    for path in ('/admin/login','/login','/login/seller','/account/security','/admin/login?next=admin'):
        assert re.search(rule,path)
    assert not re.search(rule,'/assets/app.js')
