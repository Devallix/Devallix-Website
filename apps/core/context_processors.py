from django.conf import settings as django_settings
from django.urls import NoReverseMatch, reverse

from apps.core.models import SiteSettings
from apps.core.utils import breadcrumbs_json_ld, json_ld


# Breadcrumb trails for section-level pages. Detail pages build their own trail
# in their views.
_BREADCRUMB_PAGES = {
    'core:skills': (('Skills', 'core:skills'),),
    'core:privacy_policy': (('Privacy Policy', 'core:privacy_policy'),),
    'core:terms': (('Terms of Service', 'core:terms'),),
    'portfolio:portfolio': (('Portfolio', 'portfolio:portfolio'),),
    'desktop_apps:app_list': (('Desktop Apps', 'desktop_apps:app_list'),),
    'web_projects:project_list': (('Web Apps', 'web_projects:project_list'),),
    'mobile_apps:app_list': (('Mobile Apps', 'mobile_apps:app_list'),),
    'graphic_design:design_list': (('Graphic Design', 'graphic_design:design_list'),),
    'blog:post_list': (('Blog', 'blog:post_list'),),
    'blog:useful_website_directory': (
        ('Blog', 'blog:post_list'),
        ('Useful Websites', 'blog:useful_website_directory'),
    ),
    'testimonials:testimonial_list': (('Testimonials', 'testimonials:testimonial_list'),),
    'contact:contact': (('Contact', 'contact:contact'),),
}


def site_settings_context(request):
    try:
        site_settings = SiteSettings.load()
    except Exception:
        site_settings = None

    canonical_domain = getattr(django_settings, 'SITE_DOMAIN', request.get_host())
    base_url = f'https://{canonical_domain}'
    canonical_url = f'{base_url}{request.path}'

    site_name = site_settings.short_name if site_settings else 'Devallix'
    description = (
        (site_settings.meta_description or site_settings.site_tagline)
        if site_settings else ''
    ) or 'Portfolio, desktop applications and technical articles by Devallix.'

    og_image_url = ''
    if site_settings and site_settings.og_image:
        og_image_url = f'{base_url}{site_settings.og_image.url}'

    organization = {
        '@type': 'Organization',
        'name': site_name,
        'url': f'{base_url}/',
    }
    if site_settings:
        social_profiles = [
            site_settings.github_url,
            site_settings.linkedin_url,
            site_settings.twitter_url,
            site_settings.youtube_url,
            site_settings.facebook_url,
            site_settings.instagram_url,
        ]
        same_as = [url for url in social_profiles if url]
        if same_as:
            organization['sameAs'] = same_as
        if site_settings.email:
            organization['email'] = site_settings.email
        if site_settings.logo:
            organization['logo'] = f'{base_url}{site_settings.logo.url}'

    website = {
        '@type': 'WebSite',
        'name': site_name,
        'url': f'{base_url}/',
        'description': description,
        'inLanguage': 'en',
        'publisher': organization,
        'potentialAction': {
            '@type': 'SearchAction',
            'target': {
                '@type': 'EntryPoint',
                'urlTemplate': f'{base_url}/blog/?q={{search_term_string}}',
            },
            'query-input': 'required name=search_term_string',
        },
    }
    site_json_ld = json_ld({
        '@context': 'https://schema.org',
        '@graph': [website, organization],
    })

    data = {
        'site_settings': site_settings,
        'site_short_name': site_name,
        'site_domain': canonical_domain,
        'base_url': base_url,
        'canonical_url': canonical_url,
        'og_image_url': og_image_url,
        'site_json_ld': site_json_ld,
    }
    breadcrumbs = _page_breadcrumbs(request, base_url)
    if breadcrumbs:
        data['breadcrumbs_json_ld'] = breadcrumbs
    return data


def _page_breadcrumbs(request, base_url):
    """Return BreadcrumbList JSON for section pages, if one is defined."""
    resolver = getattr(request, 'resolver_match', None)
    view_name = getattr(resolver, 'view_name', '') if resolver else ''
    trail = _BREADCRUMB_PAGES.get(view_name)
    if not trail:
        return ''
    items = [('Home', f'{base_url}/')]
    for label, url_name in trail:
        try:
            items.append((label, f'{base_url}{reverse(url_name)}'))
        except NoReverseMatch:
            continue
    return breadcrumbs_json_ld(items)
