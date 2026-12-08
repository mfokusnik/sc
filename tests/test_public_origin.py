import unittest
from unittest.mock import patch
from types import SimpleNamespace
from app.public_origin import configured_origin, origin_allowed, public_origin, normalize_origin, customer_origin

class OriginTests(unittest.TestCase):
    def test_local(self):
        with patch.dict('os.environ',{},clear=True):
            self.assertTrue(origin_allowed('http://localhost:9232','http://localhost:9232/'))
            self.assertFalse(origin_allowed('https://localhost:9232','http://localhost:9232/'))
            self.assertFalse(origin_allowed('null','http://localhost:9232/'))
            self.assertFalse(origin_allowed('http://localhost:9232','http://localhost:9232/','cross-site'))
            self.assertTrue(origin_allowed(None,'http://localhost:9232/'))
    def test_codespaces_exact_origin(self):
        with patch.dict('os.environ',{'CODESPACE_NAME':'sc-demo','GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN':'app.github.dev','APP_PORT':'9232'},clear=True):
            origin='https://sc-demo-9232.app.github.dev'
            self.assertEqual(configured_origin(),origin)
            self.assertTrue(origin_allowed(origin,'http://web:9232/','same-origin'))
            self.assertFalse(origin_allowed('https://other-9232.app.github.dev','http://web:9232/','same-origin'))
            self.assertFalse(origin_allowed(origin,'http://web:9232/','cross-site'))
            self.assertEqual(public_origin(SimpleNamespace(base_url='http://web:9232/')),origin)
    def test_no_manual_origin_required(self):
        with patch.dict('os.environ',{},clear=True):
            self.assertIsNone(configured_origin())
            request=SimpleNamespace(headers={'host':'sc.example.org','x-forwarded-proto':'https'},url=SimpleNamespace(scheme='http'),base_url='http://sc.example.org/')
            self.assertEqual(public_origin(request),'https://sc.example.org')
            for v in ('https://sc.example.org.evil.test','https://sc.example.org@evil.test','https://sc.example.org/evil','https://sc.example.org:12345','null'):
                self.assertFalse(origin_allowed(v,'https://sc.example.org/'))
    def test_codespaces_proxy_without_environment(self):
        with patch.dict('os.environ',{},clear=True):
            origin='https://sc-demo-9232.app.github.dev'
            self.assertTrue(origin_allowed(origin,'http://web:9232/','same-origin'))
            self.assertFalse(origin_allowed(origin,'http://web:9232/','same-site'))
            self.assertFalse(origin_allowed('https://evil.example','http://web:9232/','same-origin'))
            self.assertFalse(origin_allowed('https://sc-demo-9999.app.github.dev','http://web:9232/','same-origin'))
        with patch.dict('os.environ',{'CODESPACE_NAME':'different','APP_PORT':'9232'},clear=True):
            self.assertFalse(origin_allowed(origin,'http://web:9232/','same-origin'))
    def test_codespaces_name_without_domain(self):
        with patch.dict('os.environ',{'CODESPACE_NAME':'sc-demo','GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN':'','APP_PORT':'9232'},clear=True):
            origin='https://sc-demo-9232.app.github.dev'
            self.assertEqual(configured_origin(),origin)
            self.assertTrue(origin_allowed(origin,'http://web:9232/'))
            self.assertFalse(origin_allowed('https://other-9232.app.github.dev','http://web:9232/','same-origin'))
            self.assertFalse(origin_allowed(origin,'http://web:9232/','cross-site'))
    def test_codespaces_proxy_preserves_exact_host(self):
        with patch.dict('os.environ',{},clear=True):
            origin='https://sc-demo-9232.app.github.dev'
            base='http://sc-demo-9232.app.github.dev/'
            self.assertTrue(origin_allowed(origin,base))
            self.assertTrue(origin_allowed(origin,base,'same-origin'))
            self.assertFalse(origin_allowed(origin,base,'cross-site'))
            self.assertFalse(origin_allowed('https://other-9232.app.github.dev',base))
            self.assertFalse(origin_allowed(origin,'http://web:9232/'))
        with patch.dict('os.environ',{'CODESPACE_NAME':'different','APP_PORT':'9232'},clear=True):
            self.assertFalse(origin_allowed(origin,base))
    def test_codespaces_rewritten_localhost_origin(self):
        for env in ({'CODESPACE_NAME':'sc-demo','APP_PORT':'9232'},
                    {'CODESPACE_NAME':'sc-demo','APP_PORT':'9232','GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN':'app.github.dev'}):
            with patch.dict('os.environ',env,clear=True):
                origin='https://localhost:9232'
                base='http://localhost:9232/'
                self.assertTrue(origin_allowed(origin,base,'same-origin'))
                for site in ('same-site','cross-site',None,'none'):
                    self.assertFalse(origin_allowed(origin,base,site))
                self.assertFalse(origin_allowed('https://localhost:9999',base,'same-origin'))
                self.assertFalse(origin_allowed(origin,'http://localhost:9999/','same-origin'))
                self.assertFalse(origin_allowed(origin,'http://web:9232/','same-origin'))
                self.assertFalse(origin_allowed('https://evil.example:9232',base,'same-origin'))
                self.assertFalse(origin_allowed('https://127.0.0.1:9232',base,'same-origin'))
        with patch.dict('os.environ',{},clear=True):
            self.assertFalse(origin_allowed('https://localhost:9232','http://localhost:9232/','same-origin'))
    def test_normalization(self):
        self.assertEqual(normalize_origin('http://127.0.0.1:80/'),'http://127.0.0.1')
        self.assertEqual(normalize_origin('http://[::1]:9232/'),'http://[::1]:9232')
        self.assertIsNone(normalize_origin('https://x:abc'))
        self.assertIsNone(normalize_origin('https://x/?foo'))

if __name__=='__main__':unittest.main()


class CustomerOriginTests(unittest.TestCase):
    def test_separate_port_and_admin_override(self):
        req=SimpleNamespace(headers={'host':'localhost:9232'},url=SimpleNamespace(scheme='http'),base_url='http://localhost:9232/')
        with patch.dict('os.environ',{},clear=True):
            self.assertEqual(customer_origin(req),'http://localhost:9233')
            self.assertEqual(customer_origin(req,'https://service.example.org'),'https://service.example.org')
            req.headers={'host':'sc-demo-9232.app.github.dev','x-forwarded-proto':'https'}
            self.assertEqual(customer_origin(req),'https://sc-demo-9233.app.github.dev')
        with patch.dict('os.environ',{'CODESPACE_NAME':'sc-demo','APP_PORT':'9232'},clear=True):
            self.assertEqual(customer_origin(req),'https://sc-demo-9233.app.github.dev')
