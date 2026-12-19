import tempfile
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.staticfiles.storage import StaticFilesStorage
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone

from apps.blog.models import BlogPost
from apps.core.models import SiteSettings
from apps.desktop_apps.models import DesktopApplication

ROBOTS_AGENTS = [
    'Googlebot',
    'Googlebot-Image',
    'Bingbot',
    'Yandex',
    'Baiduspider',
    'Yeti',
    'Applebot',
    'DuckDuckBot',
    'Slurp',
    'GPTBot',
    'OAI-SearchBot',
    'ChatGPT-User',
    'Google-Extended',
    'ClaudeBot',
    'anthropic-ai',
    'PerplexityBot',
    'Perplexity-User',
    'CCBot',
    'Bytespider',
    'Amazonbot',
    'Applebot-Extended',
    'Meta-ExternalAgent',
    'cohere-ai',
    'AhrefsBot',
    'SemrushBot',
    'MJ12bot',
    'DotBot',
    'BLEXBot',
    'DataForSeoBot',
    'archive.org_bot',
]


class RobotsAndLlmsTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_robots_txt_allows_requested_crawlers(self):
        response = self.client.get('/robots.txt')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'text/plain; charset=utf-8')
        self.assertEqual(response['Cache-Control'], 'public, max-age=86400')

        body = response.content.decode()
        for agent in ROBOTS_AGENTS:
            self.assertIn(f'User-agent: {agent}\nDisallow:\n', body)
        self.assertNotIn('User-agent: *\nDisallow:\n', body)
        self.assertIn(
            'User-agent: *\n'
            'Content-Signal: ai-train=no, search=yes, ai-input=no\n'
            'Disallow: /accounts/\n'
            'Disallow: /dashboard/\n'
            'Disallow: /admin/\n',
            body,
        )
        self.assertIn(f'Sitemap: https://{settings.SITE_DOMAIN}/sitemap.xml', body)

    def test_llms_txt_is_available_and_lists_key_pages(self):
        site = SiteSettings.load()
        response = self.client.get('/llms.txt')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'text/plain; charset=utf-8')
        self.assertEqual(response['Cache-Control'], 'public, max-age=21600')
        body = response.content.decode()
        self.assertIn(f'# {site.site_name}', body)
        self.assertIn('## Key pages', body)
        self.assertIn(f'[Desktop applications](https://{settings.SITE_DOMAIN}/desktop-apps/)', body)
        self.assertIn(f'[Blog](https://{settings.SITE_DOMAIN}/blog/)', body)
        self.assertIn(f'Sitemap: https://{settings.SITE_DOMAIN}/sitemap.xml', body)

    def test_static_assets_use_whitenoise_prefix_and_manifest_storage(self):
        self.assertEqual(settings.STATIC_URL, '/assets/')
        self.assertEqual(
            settings.STORAGES['staticfiles']['BACKEND'],
            'whitenoise.storage.CompressedManifestStaticFilesStorage',
        )


@override_settings(STORAGES={
    'default': {
        'BACKEND': 'django.core.files.storage.FileSystemStorage',
    },
    'staticfiles': {
        'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage',
    },
})
class MediaCacheTests(TestCase):
    def setUp(self):
        self.media_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.media_dir.cleanup)
        self.settings_override = override_settings(MEDIA_ROOT=self.media_dir.name)
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)

        image_dir = Path(self.media_dir.name) / 'uploads'
        image_dir.mkdir()
        (image_dir / 'sample.txt').write_text('sample media', encoding='utf-8')

    def test_media_file_has_explicit_public_cache_header(self):
        response = self.client.get('/media/uploads/sample.txt')
        self.addCleanup(response.close)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(b''.join(response.streaming_content), b'sample media')
        self.assertEqual(
            response['Cache-Control'],
            f'public, max-age={settings.MEDIA_CACHE_SECONDS}',
        )


@override_settings(STORAGES={
    'default': {
        'BACKEND': 'django.core.files.storage.FileSystemStorage',
    },
    'staticfiles': {
        'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage',
    },
})
class SeoMarkupTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = get_user_model().objects.create_user(
            username='writer',
            password='test-pass-123',
        )

    def test_home_page_has_canonical_social_and_site_schema(self):
        response = self.client.get('/')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, f'<link rel="canonical" href="https://{settings.SITE_DOMAIN}/">')
        self.assertContains(response, f'<meta property="og:url" content="https://{settings.SITE_DOMAIN}/">')
        self.assertContains(response, '<meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1">')
        self.assertContains(response, 'application/ld+json')
        self.assertContains(response, '"@type": "WebSite"')

    def test_blog_post_has_article_schema_and_custom_metadata(self):
        post = BlogPost.objects.create(
            title='Deploying Django on a Budget',
            slug='deploying-django-on-a-budget',
            author=self.user,
            content='A practical guide to shipping a Django site.',
            excerpt='A short guide to deploying Django without overspending.',
            status='published',
            published_at=timezone.now(),
            meta_title='Django Deployment Guide',
            meta_description='Learn how to deploy Django efficiently.',
        )

        response = self.client.get(post.get_absolute_url())

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '<title>Django Deployment Guide | DevPortfolio</title>')
        self.assertContains(response, '<meta name="description" content="Learn how to deploy Django efficiently.">')
        self.assertContains(response, '"@type": "BlogPosting"')
        self.assertContains(response, '"description": "Learn how to deploy Django efficiently."')
        self.assertContains(response, '"headline": "Deploying Django on a Budget"')
        self.assertContains(response, '"@type": "Person"')
        self.assertContains(
            response,
            f'<link rel="canonical" href="https://{settings.SITE_DOMAIN}{post.get_absolute_url()}">',
        )

    def test_noindex_post_is_not_in_sitemap(self):
        post = BlogPost.objects.create(
            title='Thin duplicate article',
            slug='thin-duplicate-article',
            author=self.user,
            content='A very short article.',
            status='published',
            published_at=timezone.now(),
            noindex=True,
        )
        response = self.client.get('/sitemap.xml')
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, post.get_absolute_url())

    def test_desktop_app_has_software_application_schema(self):
        app = DesktopApplication.objects.create(
            name='Ledger Lite',
            slug='ledger-lite',
            short_description='A small offline bookkeeping app.',
            description='A small offline bookkeeping app for freelancers.',
            version='1.2.0',
            platform='windows',
            installer_url='https://example.com/ledger-lite.exe',
            published=True,
        )

        response = self.client.get(app.get_absolute_url())

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '"@type": "SoftwareApplication"')
        self.assertContains(response, '"name": "Ledger Lite"')
        self.assertContains(response, '"softwareVersion": "1.2.0"')
        self.assertContains(response, '"operatingSystem": "Windows"')


@override_settings(DEBUG=False, ALLOWED_HOSTS=['devallix.com', 'www.devallix.com', 'testserver'])
class CanonicalRedirectTests(TestCase):
    def test_http_redirects_to_https_on_canonical_host(self):
        response = self.client.get('/about/?ref=gsc', HTTP_HOST='www.devallix.com')
        self.assertEqual(response.status_code, 301)
        self.assertEqual(response['Location'], 'https://www.devallix.com/about/?ref=gsc')

    def test_non_www_redirects_to_www(self):
        response = self.client.get('/about/', secure=True, HTTP_HOST='devallix.com')
        self.assertEqual(response.status_code, 301)
        self.assertEqual(response['Location'], 'https://www.devallix.com/about/')

    def test_https_www_is_not_redirected(self):
        response = self.client.get('/about/', secure=True, HTTP_HOST='www.devallix.com')
        self.assertEqual(response.status_code, 200)

    def test_local_dev_host_is_not_redirected(self):
        with override_settings(DEBUG=True):
            response = self.client.get('/about/', HTTP_HOST='testserver')
        self.assertEqual(response.status_code, 200)

    def test_append_slash_is_strict(self):
        self.assertTrue(settings.APPEND_SLASH)
        response = self.client.get('/about', HTTP_HOST='testserver')
        self.assertEqual(response.status_code, 301)
        self.assertEqual(response['Location'], '/about/')

    def test_legacy_404_urls_are_permanently_redirected(self):
        category = self.client.get('/blog/category/websites/', HTTP_HOST='testserver')
        self.assertEqual(category.status_code, 301)
        self.assertEqual(category['Location'], '/blog/useful-website-directory/')

        email = self.client.get('/cdn-cgi/l/email-protection', HTTP_HOST='testserver')
        self.assertEqual(email.status_code, 301)
        self.assertEqual(email['Location'], '/contact/')


class EmailObfuscationTests(TestCase):
    def test_email_is_not_left_in_cloudflare_detectable_form(self):
        from apps.core.templatetags.content_extras import obfuscated_email

        rendered = obfuscated_email('devallix@yahoo.com')
        self.assertNotIn('devallix@yahoo.com', rendered)
        self.assertIn('devallix&#64;yahoo&#46;com', rendered)
