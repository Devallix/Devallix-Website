from django.conf import settings as django_settings

from apps.core.models import SiteSettings
from apps.core.utils import json_ld


def site_settings_context(request):
    try:
        site_settings = SiteSettings.load()
    except Exception:
        site_settings = None

    canonical_domain = getattr(django_settings, 'SITE_DOMAIN', request.get_host())
    base_url = f'https://{canonical_domain}'
    canonical_url = f'{base_url}{request.path}'

    site_name = site_settings.site_name if site_settings else 'Devallix'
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

    return {
        'site_settings': site_settings,
        'canonical_url': canonical_url,
        'og_image_url': og_image_url,
        'site_json_ld': site_json_ld,
    }
