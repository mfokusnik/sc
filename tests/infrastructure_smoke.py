"""Lightweight tests runnable inside the production image, no pytest required."""
import unittest
from unittest.mock import patch
from fastapi import HTTPException
from app.infrastructure import Routes, normalize, addresses, caddyfile, check_dns

class InfrastructureTests(unittest.TestCase):
    def test_domain_and_ip_routes(self):
        b=normalize(Routes(ip='8.8.8.8',site_mode='domain',site_domain='Пример.рф',www=True,staff_mode='ip'))
        self.assertEqual(b.site_domain,'xn--e1afmkfd.xn--p1ai')
        config=caddyfile(b)
        self.assertIn('reverse_proxy site:9233',config)
        self.assertIn('reverse_proxy web:9232',config)
        self.assertIn('default_sni 8.8.8.8',config)
        self.assertIn('profile shortlived',config)
        self.assertEqual(addresses(b)['staff'],'https://8.8.8.8')

    def test_disabled_managed_site_has_no_customer_url(self):
        from app.public_origin import customer_origin
        with patch.dict('os.environ', {'SC_PROXY_ADMIN':'http://172.31.93.2:2019'}):
            self.assertEqual(customer_origin(None), '')
            self.assertEqual(customer_origin(None, 'https://site.example'), 'https://site.example')

    def test_separate_ip_ports(self):
        b=normalize(Routes(ip='8.8.8.8',site_mode='ip',staff_mode='ip'))
        self.assertEqual(addresses(b),{'site':'https://8.8.8.8:8443','staff':'https://8.8.8.8'})

    def test_reject_invalid_input(self):
        for body in (Routes(site_mode='domain',site_domain='a.ru { evil'),
                     Routes(staff_mode='ip',ip='127.0.0.1'),
                     Routes(site_mode='domain',site_domain='a.ru',www=True,staff_mode='domain',staff_domain='www.a.ru')):
            with self.assertRaises(HTTPException):normalize(body)

    def test_dns(self):
        b=normalize(Routes(ip='8.8.8.8',site_mode='domain',site_domain='example.com'))
        with patch('app.infrastructure.socket.getaddrinfo',return_value=[(None,None,None,None,('8.8.8.8',443))]):
            self.assertTrue(check_dns(b)[0]['matches'])

if __name__=='__main__':unittest.main()
