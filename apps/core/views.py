from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.staticfiles import finders
from django.db.models import Count
from django.http import FileResponse, Http404, HttpResponse
from django.urls import reverse
from django.views.decorators.cache import cache_control
from django.views.static import serve as static_serve
from django.views.generic import TemplateView

from apps.core.models import SiteSettings
from apps.core.utils import breadcrumbs_json_ld, json_ld
from apps.desktop_apps.models import DesktopApplication
from apps.web_projects.models import WebProject
from apps.mobile_apps.models import MobileApp
from apps.testimonials.models import Testimonial
from apps.portfolio.models import Skill, SkillCategory
from apps.blog.models import BlogPost, BlogSubCategory, BlogCategory
from apps.graphic_design.models import GraphicDesignProject

FAVICON_MIME_TYPES = {
    '.ico': 'image/x-icon',
    '.png': 'image/png',
    '.svg': 'image/svg+xml',
    '.gif': 'image/gif',
    '.jpg': 'image/jpeg',
    '.jpeg': 'image/jpeg',
    '.webp': 'image/webp',
}


@cache_control(public=True, max_age=60 * 60 * 24)
def favicon(request):
    """Serve the uploaded favicon, falling back to the bundled icon.

    This uses a stable URL instead of a /media/ URL so the icon still works
    when media files are not served directly by the web server.
    """
    site = SiteSettings.load()

    if site.favicon:
        try:
            path = Path(site.favicon.path)
        except (ValueError, OSError):
            path = None
        if path and path.is_file():
            content_type = FAVICON_MIME_TYPES.get(
                path.suffix.lower(), 'image/x-icon'
            )
            return FileResponse(open(path, 'rb'), content_type=content_type)

    fallback = finders.find('images/favicon.ico')
    if fallback:
        return FileResponse(open(fallback, 'rb'), content_type='image/x-icon')

    collected = Path(settings.STATIC_ROOT) / 'images' / 'favicon.ico'
    if collected.is_file():
        return FileResponse(open(collected, 'rb'), content_type='image/x-icon')

    raise Http404('Favicon not found')


ROBOTS_TXT = """User-agent: Googlebot
Disallow:

User-agent: Googlebot-Image
Disallow:

User-agent: Bingbot
Disallow:

User-agent: Yandex
Disallow:

User-agent: Baiduspider
Disallow:

User-agent: Yeti
Disallow:

User-agent: Applebot
Disallow:

User-agent: DuckDuckBot
Disallow:

User-agent: Slurp
Disallow:

User-agent: GPTBot
Disallow:

User-agent: OAI-SearchBot
Disallow:

User-agent: ChatGPT-User
Disallow:

User-agent: Google-Extended
Disallow:

User-agent: ClaudeBot
Disallow:

User-agent: anthropic-ai
Disallow:

User-agent: PerplexityBot
Disallow:

User-agent: Perplexity-User
Disallow:

User-agent: CCBot
Disallow:

User-agent: Bytespider
Disallow:

User-agent: Amazonbot
Disallow:

User-agent: Applebot-Extended
Disallow:

User-agent: Meta-ExternalAgent
Disallow:

User-agent: cohere-ai
Disallow:

User-agent: AhrefsBot
Disallow:

User-agent: SemrushBot
Disallow:

User-agent: MJ12bot
Disallow:

User-agent: DotBot
Disallow:

User-agent: BLEXBot
Disallow:

User-agent: DataForSeoBot
Disallow:

User-agent: archive.org_bot
Disallow:

User-agent: *
Disallow: /accounts/
Disallow: /dashboard/
Disallow: /admin/

Sitemap: https://www.devallix.com/sitemap.xml
"""


@cache_control(public=True, max_age=60 * 60 * 24)
def robots_txt(request):
    """Serve /robots.txt from the site root."""
    return HttpResponse(ROBOTS_TXT, content_type='text/plain; charset=utf-8')


def media_file(request, path):
    """Serve uploaded media with an explicit browser cache policy.

    The production host's static-file mapping does not add cache headers, so
    media requests must reach Django. The URL prefix remains `/media/` to keep
    existing image URLs working.
    """
    response = static_serve(request, path, document_root=settings.MEDIA_ROOT)
    if settings.DEBUG:
        response['Cache-Control'] = 'no-cache'
    else:
        response['Cache-Control'] = (
            f'public, max-age={settings.MEDIA_CACHE_SECONDS}'
        )
    return response


@cache_control(public=True, max_age=60 * 60 * 6)
def llms_txt(request):
    """Serve a concise, machine-readable site summary for AI crawlers."""
    site = SiteSettings.load()
    domain = getattr(settings, 'SITE_DOMAIN', request.get_host())
    base_url = f'https://{domain}'
    description = (
        site.meta_description
        or site.site_tagline
        or 'Portfolio, desktop applications and technical articles by Devallix.'
    )

    lines = [
        f'# {site.short_name}',
        '',
        f'> {description}',
        '',
        'This file is a concise index of the public site for AI assistants.',
        'Full details are available on the linked pages.',
        '',
        '## Key pages',
    ]
    for url_name, label in (
        ('core:home', 'Home'),
        ('core:about', 'About'),
        ('core:skills', 'Skills'),
        ('portfolio:portfolio', 'Portfolio'),
        ('desktop_apps:app_list', 'Desktop applications'),
        ('web_projects:project_list', 'Web projects'),
        ('mobile_apps:app_list', 'Mobile applications'),
        ('graphic_design:design_list', 'Graphic design'),
        ('blog:post_list', 'Blog'),
        ('testimonials:testimonial_list', 'Testimonials'),
        ('contact:contact', 'Contact'),
        ('core:privacy_policy', 'Privacy policy'),
        ('core:terms', 'Terms'),
    ):
        lines.append(f'- [{label}]({base_url}{reverse(url_name)})')

    apps = DesktopApplication.objects.filter(published=True).order_by('name')[:50]
    if apps:
        lines += ['', '## Desktop applications']
        for app in apps:
            summary = (app.meta_description or app.short_description or '').strip()
            lines.append(f'- [{app.name}]({base_url}{app.get_absolute_url()}): {summary}')

    posts = BlogPost.objects.filter(status='published').order_by('-published_at')[:20]
    if posts:
        lines += ['', '## Recent articles']
        for post in posts:
            lines.append(f'- [{post.title}]({base_url}{post.get_absolute_url()})')

    if site.email:
        lines += ['', '## Contact', f'Email: {site.email}']
    if site.github_url:
        lines.append(f'GitHub: {site.github_url}')
    if site.linkedin_url:
        lines.append(f'LinkedIn: {site.linkedin_url}')

    lines += ['', f'Sitemap: {base_url}/sitemap.xml']
    return HttpResponse('\n'.join(lines) + '\n', content_type='text/plain; charset=utf-8')


class HomeView(TemplateView):
    template_name = 'core/home.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        apps = list(DesktopApplication.objects.filter(published=True))
        projects = list(WebProject.objects.prefetch_related('technologies'))

        context['featured_apps'] = [app for app in apps if app.featured][:6]
        context['latest_apps'] = sorted(
            apps, key=lambda app: app.created_at, reverse=True
        )[:6]
        context['featured_projects'] = [project for project in projects if project.featured][:6]
        context['latest_projects'] = sorted(
            (project for project in projects if project.status == 'completed'),
            key=lambda project: project.created_at,
            reverse=True,
        )[:6]
        context['featured_mobile_apps'] = MobileApp.objects.filter(
            featured=True, status='completed'
        ).prefetch_related('technologies')[:6]
        context['featured_designs'] = GraphicDesignProject.objects.filter(
            featured=True, published=True
        )[:6]
        context['useful_website_subcategories'] = BlogSubCategory.objects.filter(
            is_active=True,
            category__is_useful_websites_directory=True
        ).select_related('category').annotate(
            posts_count=Count('posts')
        ).order_by('display_order', 'name')[:4]
        context['testimonials'] = Testimonial.objects.filter(
            featured=True, is_active=True
        )[:5]
        context['skills'] = Skill.objects.filter(is_featured=True)[:12]
        context['featured_posts'] = BlogPost.objects.filter(
            status='published', featured=True
        ).select_related('author', 'category').prefetch_related('tags')[:4]
        context['stats'] = {
            'apps_built': len(apps),
            'web_projects': sum(1 for project in projects if project.status == 'completed'),
            'total_downloads': sum(app.download_count for app in apps),
        }
        return context


class AboutView(TemplateView):
    template_name = 'core/about.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        base_url = f'https://{settings.SITE_DOMAIN}'
        site = SiteSettings.load()
        user = (
            get_user_model().objects.filter(is_superuser=True).first()
            or get_user_model().objects.first()
        )

        person = {
            '@type': 'Person',
            'name': site.short_name,
            'url': f'{base_url}/about/',
            'jobTitle': 'Full-Stack Software Developer & Graphic Designer',
            'worksFor': {
                '@type': 'Organization',
                'name': site.short_name,
                'url': f'{base_url}/',
            },
        }
        if user:
            full_name = user.get_full_name().strip()
            if full_name:
                person['name'] = full_name
            if user.job_title:
                person['jobTitle'] = user.job_title
            if user.bio:
                person['description'] = user.bio[:300]
            else:
                person['description'] = (
                    'Full-stack software developer and graphic designer building '
                    'high-performance web, desktop and mobile applications.'
                )
            if user.avatar:
                person['image'] = f'{base_url}{user.avatar.url}'
            same_as = [
                url for url in (
                    user.website, user.github, user.linkedin, user.twitter
                ) if url
            ]
            if same_as:
                person['sameAs'] = same_as

        context['person_json_ld'] = json_ld({
            '@context': 'https://schema.org',
            '@graph': [person],
        })
        context['breadcrumbs_json_ld'] = breadcrumbs_json_ld([
            ('Home', f'{base_url}/'),
            ('About', f'{base_url}/about/'),
        ])
        return context


class SkillsView(TemplateView):
    template_name = 'core/skills.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['categories'] = SkillCategory.objects.prefetch_related('skills').all()
        context['skills'] = Skill.objects.select_related('category').all()
        return context


class PrivacyPolicyView(TemplateView):
    template_name = 'core/privacy_policy.html'


class TermsView(TemplateView):
    template_name = 'core/terms.html'
