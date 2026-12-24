from django.contrib.sitemaps.views import sitemap
from django.urls import path
from django.views.decorators.cache import cache_page
from django.views.generic import RedirectView
from . import views
from .sitemaps import sitemaps

app_name = 'core'

urlpatterns = [
    path('favicon.ico', views.favicon, name='favicon'),
    path('robots.txt', views.robots_txt, name='robots_txt'),
    # Cloudflare's email obfuscator used to emit this URL; keep old links/crawls
    # from 404ing by pointing them at the contact page.
    path(
        'cdn-cgi/l/email-protection',
        RedirectView.as_view(pattern_name='contact:contact', permanent=True),
        name='legacy_email_protection',
    ),
    path('llms.txt', views.llms_txt, name='llms_txt'),
    path('.well-known/api-catalog', views.api_catalog, name='api_catalog'),
    path('openapi.json', views.openapi_spec, name='openapi_spec'),
    path('api/docs/', views.api_docs, name='api_docs'),
    path('api/health/', views.api_health, name='api_health'),
    path('media/<path:path>', views.media_file, name='media_file'),
    path(
        'sitemap.xml',
        cache_page(60 * 5)(sitemap),
        {'sitemaps': sitemaps},
        name='sitemap',
    ),
    path('', views.HomeView.as_view(), name='home'),
    path('about/', views.AboutView.as_view(), name='about'),
    path('skills/', views.SkillsView.as_view(), name='skills'),
    path('hire-django-developer/', views.HireDjangoDeveloperView.as_view(), name='hire_django_developer'),
    path('privacy-policy/', views.PrivacyPolicyView.as_view(), name='privacy_policy'),
    path('terms/', views.TermsView.as_view(), name='terms'),
]
