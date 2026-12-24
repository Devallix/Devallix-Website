from django.conf import settings
from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from apps.blog.models import BlogCategory, BlogPost, BlogSubCategory
from apps.core.models import SiteSettings
from apps.desktop_apps.models import DesktopApplication
from apps.mobile_apps.models import MobileApp
from apps.web_projects.models import WebProject
from apps.graphic_design.models import GraphicDesignProject


class CanonicalDomainSitemap(Sitemap):
    """Always emit the canonical site domain, regardless of request host."""

    protocol = 'https'

    def get_domain(self, site=None):
        return settings.SITE_DOMAIN


class StaticViewSitemap(CanonicalDomainSitemap):
    """Public pages that are always available."""

    changefreq = 'weekly'
    priority = 0.8

    def items(self):
        return [
            'core:home',
            'core:about',
            'core:skills',
            'core:hire_django_developer',
            'portfolio:portfolio',
            'desktop_apps:app_list',
            'web_projects:project_list',
            'mobile_apps:app_list',
            'graphic_design:design_list',
            'blog:post_list',
            'blog:useful_website_directory',
            'testimonials:testimonial_list',
            'contact:contact',
            'core:privacy_policy',
            'core:terms',
        ]

    def location(self, item):
        return reverse(item)

    def lastmod(self, item):
        settings_obj = SiteSettings.load()
        return settings_obj.updated_at if settings_obj else None


class BlogPostSitemap(CanonicalDomainSitemap):
    changefreq = 'weekly'
    priority = 0.7

    def items(self):
        posts = (
            BlogPost.objects.filter(status='published')
            .select_related('category')
            .order_by('-published_at')
        )
        # Thin directory entries and manually noindexed posts are intentionally
        # kept out of the sitemap so crawl budget goes to indexable pages.
        return [post for post in posts if post.is_indexable]

    def lastmod(self, obj):
        return obj.updated_at


class BlogCategorySitemap(CanonicalDomainSitemap):
    """Only categories that actually contain published articles."""

    changefreq = 'weekly'
    priority = 0.5

    def items(self):
        categories = (
            BlogCategory.objects.filter(
                posts__status='published', is_useful_websites_directory=False
            )
            .distinct()
            .prefetch_related('posts')
            .order_by('name')
        )
        return [
            category for category in categories
            if any(post.is_indexable for post in category.posts.all() if post.status == 'published')
        ]

    def location(self, item):
        return reverse('blog:category_detail', kwargs={'slug': item.slug})

    def lastmod(self, obj):
        return None


class DirectorySubCategorySitemap(CanonicalDomainSitemap):
    changefreq = 'weekly'
    priority = 0.6

    def items(self):
        subcategories = (
            BlogSubCategory.objects.filter(
                is_active=True,
                category__is_useful_websites_directory=True,
                posts__status='published',
            )
            .select_related('category')
            .prefetch_related('posts')
            .order_by('display_order', 'name')
            .distinct()
        )
        return [
            subcategory for subcategory in subcategories
            if any(
                post.status == 'published' and post.is_indexable
                for post in subcategory.posts.all()
            )
        ]

    def location(self, item):
        return reverse('blog:useful_website_directory_subcategory', kwargs={'slug': item.slug})

    def lastmod(self, obj):
        return None


class WebProjectSitemap(CanonicalDomainSitemap):
    changefreq = 'monthly'
    priority = 0.6

    def items(self):
        return [p for p in WebProject.objects.filter(status='completed') if p.is_indexable]

    def lastmod(self, obj):
        return obj.updated_at


class DesktopApplicationSitemap(CanonicalDomainSitemap):
    changefreq = 'monthly'
    priority = 0.6

    def items(self):
        return DesktopApplication.objects.filter(published=True, noindex=False)

    def lastmod(self, obj):
        return obj.updated_at


class MobileAppSitemap(CanonicalDomainSitemap):
    changefreq = 'monthly'
    priority = 0.6

    def items(self):
        return MobileApp.objects.filter(status='completed', noindex=False)

    def lastmod(self, obj):
        return obj.updated_at


class GraphicDesignSitemap(CanonicalDomainSitemap):
    changefreq = 'monthly'
    priority = 0.6

    def items(self):
        return [p for p in GraphicDesignProject.objects.filter(published=True) if p.is_indexable]

    def lastmod(self, obj):
        return obj.updated_at


sitemaps = {
    'static': StaticViewSitemap,
    'blog': BlogPostSitemap,
    'blog-categories': BlogCategorySitemap,
    'directory-subcategories': DirectorySubCategorySitemap,
    'web-projects': WebProjectSitemap,
    'desktop-apps': DesktopApplicationSitemap,
    'mobile-apps': MobileAppSitemap,
    'graphic-design': GraphicDesignSitemap,
}
