from datetime import timedelta
from io import BytesIO
import shutil
import tempfile

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, Client, override_settings
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from apps.blog.models import BlogPost, BlogCategory, Comment, PostLike
from apps.contact.models import ContactMessage
from apps.desktop_apps.models import ApplicationCategory, DesktopApplication, Screenshot, MAX_SCREENSHOTS
from apps.downloads.models import Download
from apps.newsletter.models import NewsletterSubscriber
from apps.web_projects.models import WebProject, ProjectImage, MAX_PROJECT_IMAGES

User = get_user_model()


class BlogCategoryDashboardTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.staff_user = User.objects.create_user(
            username='staff_test',
            email='staff@example.com',
            password='testpassword123',
            is_staff=True
        )
        self.regular_user = User.objects.create_user(
            username='regular_test',
            email='regular@example.com',
            password='testpassword123',
            is_staff=False
        )
        self.client.login(username='staff_test', password='testpassword123')

    def test_blog_category_slug_generation_and_uniqueness(self):
        cat1 = BlogCategory.objects.create(name='Artificial Intelligence')
        self.assertEqual(cat1.slug, 'artificial-intelligence')

        cat2 = BlogCategory.objects.create(name='Artificial Intelligence')
        self.assertEqual(cat2.slug, 'artificial-intelligence-1')

    def test_blog_category_list_view_staff_only(self):
        cat = BlogCategory.objects.create(name='Tech News', description='All tech news')
        response = self.client.get(reverse('dashboard:blog_category_list'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Tech News')
        self.assertContains(response, 'New Category')
        self.assertContains(response, 'Create Blog Category')

        # Check blog_list view has "Create Category" button
        blog_list_response = self.client.get(reverse('dashboard:blog_list'))
        self.assertEqual(blog_list_response.status_code, 200)
        self.assertContains(blog_list_response, 'Create Category')
        self.assertContains(blog_list_response, 'Manage Categories')

        # Regular user should be forbidden / redirected
        self.client.logout()
        self.client.login(username='regular_test', password='testpassword123')
        response = self.client.get(reverse('dashboard:blog_category_list'))
        self.assertNotEqual(response.status_code, 200)

    def test_blog_category_create_standard_post(self):
        response = self.client.post(reverse('dashboard:blog_category_create'), {
            'name': 'Cloud Computing',
            'description': 'Articles about cloud',
            'display_order': 1,
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(BlogCategory.objects.filter(name='Cloud Computing').exists())

    def test_blog_category_create_ajax_post(self):
        response = self.client.post(
            reverse('dashboard:blog_category_create'),
            {
                'name': 'Cybersecurity',
                'description': 'Security tutorials',
                'display_order': 2,
            },
            HTTP_X_REQUESTED_WITH='XMLHttpRequest'
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data.get('success'))
        self.assertEqual(data.get('name'), 'Cybersecurity')
        self.assertEqual(data.get('slug'), 'cybersecurity')
        self.assertTrue(BlogCategory.objects.filter(name='Cybersecurity').exists())

    def test_blog_category_create_ajax_validation_error(self):
        # Empty name should fail validation
        response = self.client.post(
            reverse('dashboard:blog_category_create'),
            {'name': ''},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest'
        )
        self.assertEqual(response.status_code, 400)
        data = response.json()
        self.assertFalse(data.get('success'))
        self.assertIn('name', data.get('errors', {}))

    def test_blog_category_update_and_delete(self):
        cat = BlogCategory.objects.create(name='Data Science')
        edit_url = reverse('dashboard:blog_category_edit', kwargs={'pk': cat.pk})
        response = self.client.post(edit_url, {
            'name': 'Advanced Data Science',
            'description': 'Updated description',
            'display_order': 5
        })
        self.assertEqual(response.status_code, 302)
        cat.refresh_from_db()
        self.assertEqual(cat.name, 'Advanced Data Science')

        delete_url = reverse('dashboard:blog_category_delete', kwargs={'pk': cat.pk})
        del_response = self.client.post(delete_url)
        self.assertEqual(del_response.status_code, 302)
        self.assertFalse(BlogCategory.objects.filter(pk=cat.pk).exists())

    def test_blog_list_category_filtering(self):
        cat_ai = BlogCategory.objects.create(name='AI')
        cat_web = BlogCategory.objects.create(name='Web')

        post1 = BlogPost.objects.create(
            title='AI Advances',
            author=self.staff_user,
            category=cat_ai,
            status='published'
        )
        post2 = BlogPost.objects.create(
            title='Web Frameworks',
            author=self.staff_user,
            category=cat_web,
            status='published'
        )

        # Filter by AI
        response = self.client.get(reverse('dashboard:blog_list') + f'?category={cat_ai.slug}')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'AI Advances')
        self.assertNotContains(response, 'Web Frameworks')

        # Filter by Web
        response = self.client.get(reverse('dashboard:blog_list') + f'?category={cat_web.slug}')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Web Frameworks')
        self.assertNotContains(response, 'AI Advances')

    def test_blog_post_form_recent_and_trending_checkboxes(self):
        cat = BlogCategory.objects.create(name='DevOps')
        response = self.client.post(reverse('dashboard:blog_create'), {
            'title': 'Docker Containerization Guide',
            'category': cat.id,
            'content': 'Comprehensive guide on Docker containerization best practices.',
            'status': 'published',
            'is_recent': True,
            'is_trending': True,
        })
        self.assertEqual(response.status_code, 302)
        post = BlogPost.objects.get(title='Docker Containerization Guide')
        self.assertTrue(post.is_recent)
        self.assertTrue(post.is_trending)

    def test_blog_detail_sidebar_sections_and_exclusion(self):
        cat = BlogCategory.objects.create(name='Tech')

        # Current post (also marked is_recent and is_trending to test self-exclusion)
        current_post = BlogPost.objects.create(
            title='Current Active Post',
            content='Content for current active post.',
            author=self.staff_user,
            category=cat,
            status='published',
            is_recent=True,
            is_trending=True,
        )

        # Another recent post
        recent_post = BlogPost.objects.create(
            title='Brand New Release Post',
            content='Description of brand new release.',
            author=self.staff_user,
            category=cat,
            status='published',
            is_recent=True,
            is_trending=False,
        )

        # Another trending post
        trending_post = BlogPost.objects.create(
            title='Super Popular Viral Article',
            content='Viral trends and news.',
            author=self.staff_user,
            category=cat,
            status='published',
            is_recent=False,
            is_trending=True,
            views_count=500,
        )

        # Regular post not marked for either
        plain_post = BlogPost.objects.create(
            title='Unmarked Ordinary Article',
            content='Just ordinary text.',
            author=self.staff_user,
            category=cat,
            status='published',
            is_recent=False,
            is_trending=False,
        )

        response = self.client.get(current_post.get_absolute_url())
        self.assertEqual(response.status_code, 200)

        # Both sidebar sections should be visible
        self.assertContains(response, 'Trending / Must Read')
        self.assertContains(response, 'Recent Articles')

        # Trending and Recent articles should be present with links
        self.assertContains(response, 'Super Popular Viral Article')
        self.assertContains(response, 'Brand New Release Post')
        self.assertContains(response, trending_post.get_absolute_url())
        self.assertContains(response, recent_post.get_absolute_url())

        # Unmarked post should not appear in either sidebar section
        self.assertNotIn(plain_post, response.context['recent_articles'])
        self.assertNotIn(plain_post, response.context['trending_articles'])

        # Current post should NOT appear in the sidebar list (self-exclusion)
        # Check context
        self.assertNotIn(current_post, response.context['recent_articles'])
        self.assertNotIn(current_post, response.context['trending_articles'])
        self.assertIn(recent_post, response.context['recent_articles'])
        self.assertIn(trending_post, response.context['trending_articles'])

    def test_blog_detail_sidebar_hides_when_no_articles_marked(self):
        cat = BlogCategory.objects.create(name='Design')
        post = BlogPost.objects.create(
            title='UI/UX Principles',
            content='Clean design principles.',
            author=self.staff_user,
            category=cat,
            status='published',
            is_recent=False,
            is_trending=False,
        )

        response = self.client.get(post.get_absolute_url())
        self.assertEqual(response.status_code, 200)
        # Sections should be completely hidden when 0 articles are marked
        self.assertNotContains(response, 'Trending / Must Read')
        self.assertNotContains(response, 'Recent Articles')


class DownloadStatsDashboardTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.staff_user = User.objects.create_user(
            username='analytics_staff',
            email='analytics@example.com',
            password='testpassword123',
            is_staff=True,
        )
        self.regular_user = User.objects.create_user(
            username='analytics_regular',
            email='regular@example.com',
            password='testpassword123',
            is_staff=False,
        )
        self.url = reverse('dashboard:download_stats')
        self.client.force_login(self.staff_user)

    def test_empty_analytics_page_renders_explicit_zero_states(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['total_downloads'], 0)
        self.assertEqual(response.context['month_downloads'], 0)
        self.assertEqual(response.context['app_download_stats'], [])
        self.assertEqual(response.context['platform_data'], [])
        self.assertContains(response, 'Site Analytics')
        self.assertContains(response, 'No downloads recorded yet')
        self.assertContains(response, 'Portfolio at a Glance')

    def test_analytics_uses_real_site_records(self):
        app = DesktopApplication.objects.create(
            name='Analytics App',
            short_description='Test app',
            description='Test app description',
            platform='windows',
        )
        old_download = Download.objects.create(
            application=app, ip_address='198.51.100.10'
        )
        Download.objects.filter(pk=old_download.pk).update(
            downloaded_at=timezone.now() - timedelta(days=45)
        )
        Download.objects.create(application=app, ip_address='198.51.100.11')

        post = BlogPost.objects.create(
            title='Analytics Post',
            author=self.staff_user,
            content='Post content',
            status='published',
            views_count=42,
        )
        Comment.objects.create(post=post, name='Reader', body='Great article')
        PostLike.objects.create(post=post)
        NewsletterSubscriber.objects.create(email='reader@example.com', is_active=True)
        ContactMessage.objects.create(
            name='Visitor',
            email='visitor@example.com',
            subject='Hello',
            message='Hello there',
        )

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['total_downloads'], 2)
        self.assertEqual(response.context['month_downloads'], 1)
        self.assertEqual(response.context['unique_downloaders'], 2)
        self.assertEqual(response.context['app_download_total'], 2)
        self.assertEqual(response.context['app_download_stats'][0]['share'], 100.0)
        self.assertEqual(response.context['trend_data'][-1]['count'], 1)
        self.assertEqual(response.context['total_blog_views'], 42)
        self.assertEqual(response.context['active_subscribers'], 1)
        self.assertEqual(response.context['total_messages'], 1)
        self.assertEqual(response.context['top_posts'][0].analytics_comments, 1)
        self.assertEqual(response.context['top_posts'][0].analytics_likes, 1)
        self.assertContains(response, 'Analytics App')
        self.assertContains(response, 'Analytics Post')
        self.assertContains(response, '100.0%')

    def test_analytics_is_staff_only(self):
        self.client.force_login(self.regular_user)
        response = self.client.get(self.url)
        self.assertNotEqual(response.status_code, 200)


@override_settings(MEDIA_ROOT=tempfile.mkdtemp(prefix='portfolio-test-media-'))
class ProjectScreenshotsTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(settings.MEDIA_ROOT, ignore_errors=True)

    @staticmethod
    def make_image(name='shot.png'):
        buffer = BytesIO()
        Image.new('RGB', (20, 10), color='blue').save(buffer, format='PNG')
        return SimpleUploadedFile(name, buffer.getvalue(), content_type='image/png')

    def setUp(self):
        self.staff_user = User.objects.create_user(
            username='screenshots_staff',
            email='screenshots@example.com',
            password='testpassword123',
            is_staff=True,
        )
        self.client.force_login(self.staff_user)
        self.project = WebProject.objects.create(
            name='Hire Django App',
            short_description='Test project',
            description='A test web project.',
        )

    def base_data(self):
        return {
            'name': self.project.name,
            'short_description': self.project.short_description,
            'description': self.project.description,
            'status': 'completed',
        }

    def test_edit_form_renders_existing_screenshots_and_multiple_upload(self):
        ProjectImage.objects.create(
            project=self.project, image=self.make_image('existing.png'), caption='Home',
        )
        response = self.client.get(reverse('dashboard:project_edit', kwargs={'pk': self.project.pk}))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="delete_screenshots"')
        self.assertContains(response, 'multiple')
        self.assertContains(response, '1 of 10 screenshots uploaded')

    def test_upload_screenshots_and_public_lightbox(self):
        response = self.client.post(
            reverse('dashboard:project_edit', kwargs={'pk': self.project.pk}),
            {**self.base_data(), 'screenshots': [self.make_image('a.png'), self.make_image('b.png')]},
        )
        self.assertEqual(response.status_code, 302)
        images = list(self.project.images.all())
        self.assertEqual(len(images), 2)
        self.assertEqual([img.display_order for img in images], [0, 1])

        public = self.client.get(self.project.get_absolute_url())
        self.assertEqual(public.status_code, 200)
        self.assertContains(public, 'screenshotLightbox')
        self.assertContains(public, 'data-bs-toggle="modal"')
        self.assertContains(public, images[0].image.url)

    def test_max_ten_screenshots_enforced(self):
        for i in range(MAX_PROJECT_IMAGES):
            ProjectImage.objects.create(
                project=self.project, image=self.make_image(f'existing{i}.png'),
            )
        url = reverse('dashboard:project_edit', kwargs={'pk': self.project.pk})
        response = self.client.post(
            url, {**self.base_data(), 'screenshots': [self.make_image('extra.png')]},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'at most 10 screenshots')
        self.assertEqual(self.project.images.count(), MAX_PROJECT_IMAGES)

        # Removing one allows one new upload.
        first = self.project.images.first()
        response = self.client.post(
            url,
            {**self.base_data(), 'delete_screenshots': [first.pk],
             'screenshots': [self.make_image('replacement.png')]},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.project.images.count(), MAX_PROJECT_IMAGES)
        self.assertFalse(self.project.images.filter(pk=first.pk).exists())

    def test_rejects_more_than_ten_new_files_and_invalid_images(self):
        url = reverse('dashboard:project_create')
        too_many = {**self.base_data(), 'name': 'Another App',
                    'screenshots': [self.make_image(f'new{i}.png') for i in range(11)]}
        response = self.client.post(url, too_many)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'at most 10 screenshots')

        bad = {**self.base_data(), 'name': 'Another App',
               'screenshots': [SimpleUploadedFile('bad.png', b'not an image', content_type='image/png')]}
        response = self.client.post(url, bad)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'valid image file')


@override_settings(MEDIA_ROOT=tempfile.mkdtemp(prefix='portfolio-test-media-'))
class DesktopAppScreenshotsTests(TestCase):
    @staticmethod
    def make_image(name='shot.png'):
        buffer = BytesIO()
        Image.new('RGB', (20, 10), color='green').save(buffer, format='PNG')
        return SimpleUploadedFile(name, buffer.getvalue(), content_type='image/png')

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(settings.MEDIA_ROOT, ignore_errors=True)

    def setUp(self):
        self.staff_user = User.objects.create_user(
            username='desktop_screenshots_staff',
            email='desktop-screenshots@example.com',
            password='testpassword123',
            is_staff=True,
        )
        self.client.force_login(self.staff_user)
        self.category = ApplicationCategory.objects.create(name='Utilities')
        self.app = DesktopApplication.objects.create(
            name='Test Desktop App',
            category=self.category,
            short_description='Test app',
            description='A test desktop app.',
        )

    def base_data(self):
        return {
            'name': self.app.name,
            'category': self.category.pk,
            'short_description': self.app.short_description,
            'description': self.app.description,
            'version': self.app.version,
            'platform': self.app.platform,
            'license_type': self.app.license_type,
            'published': 'on',
        }

    def test_edit_form_and_dashboard_detail_render_upload_fields(self):
        Screenshot.objects.create(application=self.app, image=self.make_image('one.png'))
        edit = self.client.get(reverse('dashboard:app_edit', kwargs={'pk': self.app.pk}))
        self.assertEqual(edit.status_code, 200)
        self.assertContains(edit, 'name="screenshots"')
        self.assertContains(edit, 'multiple')
        self.assertContains(edit, 'name="delete_screenshots"')
        self.assertContains(edit, f'1 of {MAX_SCREENSHOTS} screenshots uploaded')

        detail = self.client.get(reverse('dashboard:app_detail', kwargs={'pk': self.app.pk}))
        self.assertEqual(detail.status_code, 200)
        self.assertContains(detail, 'name="images"')
        self.assertContains(detail, 'multiple')
        self.assertContains(detail, f'1 of {MAX_SCREENSHOTS} screenshots uploaded')

    def test_app_form_upload_and_public_lightbox(self):
        response = self.client.post(
            reverse('dashboard:app_edit', kwargs={'pk': self.app.pk}),
            {**self.base_data(), 'screenshots': [self.make_image('a.png'), self.make_image('b.png')]},
        )
        self.assertEqual(response.status_code, 302)
        images = list(self.app.screenshots.all())
        self.assertEqual(len(images), 2)
        self.assertEqual([img.display_order for img in images], [0, 1])

        public = self.client.get(self.app.get_absolute_url())
        self.assertEqual(public.status_code, 200)
        self.assertContains(public, 'screenshotLightbox')
        self.assertContains(public, 'screenshot-lightbox-trigger')
        self.assertContains(public, images[0].image.url)

    def test_detail_page_upload_enforces_max_twelve(self):
        url = reverse('dashboard:screenshot_upload', kwargs={'pk': self.app.pk})
        response = self.client.post(
            url, {'images': [self.make_image(f'shot{i}.png') for i in range(MAX_SCREENSHOTS)]},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.app.screenshots.count(), MAX_SCREENSHOTS)

        too_many = self.client.post(
            url, {'images': [self.make_image('extra.png')]}, follow=True,
        )
        self.assertEqual(too_many.status_code, 200)
        self.assertContains(too_many, 'at most 12 screenshots')
        self.assertEqual(self.app.screenshots.count(), MAX_SCREENSHOTS)

        bad = self.client.post(
            reverse('dashboard:screenshot_upload', kwargs={'pk': self.app.pk}),
            {'images': [SimpleUploadedFile('bad.png', b'not an image', content_type='image/png')]},
            follow=True,
        )
        self.assertEqual(bad.status_code, 200)
        self.assertContains(bad, 'valid image file')
        self.assertEqual(self.app.screenshots.count(), MAX_SCREENSHOTS)

        public = self.client.get(self.app.get_absolute_url())
        self.assertContains(public, 'screenshotLightbox')

    def test_app_form_max_twelve_and_removal(self):
        for i in range(MAX_SCREENSHOTS):
            Screenshot.objects.create(
                application=self.app, image=self.make_image(f'existing{i}.png'),
            )
        url = reverse('dashboard:app_edit', kwargs={'pk': self.app.pk})
        response = self.client.post(
            url, {**self.base_data(), 'screenshots': [self.make_image('extra.png')]},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'at most 12 screenshots')
        self.assertEqual(self.app.screenshots.count(), MAX_SCREENSHOTS)

        first = self.app.screenshots.first()
        response = self.client.post(
            url,
            {**self.base_data(), 'delete_screenshots': [first.pk],
             'screenshots': [self.make_image('replacement.png')]},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.app.screenshots.count(), MAX_SCREENSHOTS)
        self.assertFalse(self.app.screenshots.filter(pk=first.pk).exists())
