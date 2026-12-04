from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse

from apps.desktop_apps.models import DesktopApplication
from apps.downloads.models import Download


class DownloadTrackingTests(TestCase):
    def setUp(self):
        self.app = DesktopApplication.objects.create(
            name='Test App',
            slug='test-app',
            short_description='Test application',
            description='Test application',
            installer_url='https://example.com/app.exe',
            published=True,
        )

    @patch('apps.downloads.geolocation.lookup_ip')
    def test_download_records_real_client_ip_and_location(self, lookup_ip):
        lookup_ip.return_value = {
            'country': 'Ghana',
            'country_code': 'GH',
            'region': 'Greater Accra',
            'city': 'Accra',
        }

        response = self.client.get(
            reverse('desktop_apps:download_app', args=[self.app.slug]),
            HTTP_X_REAL_IP='8.8.8.8',
            HTTP_X_FORWARDED_FOR='1.1.1.1',
        )

        self.assertRedirects(
            response,
            self.app.installer_url,
            fetch_redirect_response=False,
        )
        download = Download.objects.get()
        self.assertEqual(download.ip_address, '8.8.8.8')
        self.assertEqual(download.country_code, 'GH')
        self.assertEqual(download.city, 'Accra')
        self.assertEqual(download.location_label, 'Accra, Ghana')
        lookup_ip.assert_called_once_with('8.8.8.8')
