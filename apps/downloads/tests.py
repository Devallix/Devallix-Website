import json
from io import BytesIO
from unittest.mock import patch
from urllib.error import URLError

from django.core.cache import cache
from django.test import RequestFactory, SimpleTestCase, override_settings

from apps.core.utils import get_client_ip
from apps.downloads.geolocation import lookup_ip


class ClientIPTests(SimpleTestCase):
    def setUp(self):
        self.factory = RequestFactory()

    def test_prefers_x_real_ip(self):
        request = self.factory.get(
            '/', HTTP_X_REAL_IP='8.8.8.8', REMOTE_ADDR='10.0.4.129'
        )
        self.assertEqual(get_client_ip(request), '8.8.8.8')

    def test_falls_back_to_x_forwarded_for(self):
        request = self.factory.get(
            '/',
            HTTP_X_FORWARDED_FOR='1.1.1.1, 2.2.2.2',
            REMOTE_ADDR='10.0.4.129',
        )
        self.assertEqual(get_client_ip(request), '1.1.1.1')

    def test_falls_back_to_remote_addr(self):
        request = self.factory.get('/', REMOTE_ADDR='127.0.0.1')
        self.assertEqual(get_client_ip(request), '127.0.0.1')

    def test_ignores_invalid_header_values(self):
        request = self.factory.get(
            '/', HTTP_X_REAL_IP='not-an-ip', REMOTE_ADDR='8.8.4.4'
        )
        self.assertEqual(get_client_ip(request), '8.8.4.4')


class GeolocationTests(SimpleTestCase):
    def setUp(self):
        cache.clear()

    def test_private_ip_is_not_looked_up(self):
        with patch('apps.downloads.geolocation.urlopen') as mocked_urlopen:
            self.assertEqual(lookup_ip('10.0.4.129'), {})
            mocked_urlopen.assert_not_called()

    @override_settings(GEOIP_CACHE_SECONDS=60)
    @patch('apps.downloads.geolocation.urlopen')
    def test_public_ip_returns_location_and_is_cached(self, mocked_urlopen):
        payload = {
            'success': True,
            'country': 'Ghana',
            'country_code': 'gh',
            'region': 'Greater Accra',
            'city': 'Accra',
        }
        mocked_urlopen.return_value.__enter__.return_value = BytesIO(
            json.dumps(payload).encode()
        )

        expected = {
            'country': 'Ghana',
            'country_code': 'GH',
            'region': 'Greater Accra',
            'city': 'Accra',
        }
        self.assertEqual(lookup_ip('8.8.8.8'), expected)
        self.assertEqual(lookup_ip('8.8.8.8'), expected)
        self.assertEqual(mocked_urlopen.call_count, 1)

    @override_settings(GEOIP_CACHE_SECONDS=60)
    @patch('apps.downloads.geolocation.urlopen')
    def test_failed_lookup_fails_open(self, mocked_urlopen):
        mocked_urlopen.side_effect = URLError('unavailable')
        self.assertEqual(lookup_ip('8.8.8.8'), {})
