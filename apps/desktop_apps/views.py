from django.conf import settings
from django.http import Http404
from django.urls import reverse
from django.views.generic import ListView, DetailView, TemplateView
from django.shortcuts import get_object_or_404, redirect
from apps.core.utils import breadcrumbs_json_ld, get_client_ip, json_ld
from .models import DesktopApplication, ApplicationCategory, ApplicationVersion

# Applications that have a dedicated privacy policy page, mapped to templates.
PRIVACY_POLICY_TEMPLATES = {
    'pc-inspector': 'desktop_apps/privacy/pc_inspector.html',
}


class AppListView(ListView):
    model = DesktopApplication
    template_name = 'desktop_apps/app_list.html'
    context_object_name = 'applications'
    paginate_by = 12

    def get_queryset(self):
        qs = DesktopApplication.objects.filter(published=True).select_related('category')
        category = self.request.GET.get('category')
        platform = self.request.GET.get('platform')
        search = self.request.GET.get('q')
        sort = self.request.GET.get('sort', '-created_at')

        if category:
            qs = qs.filter(category__slug=category)
        if platform:
            qs = qs.filter(platform=platform)
        if search:
            qs = qs.filter(name__icontains=search)

        valid_sort = ['-created_at', 'name', '-download_count', 'release_date', '-release_date']
        if sort in valid_sort:
            qs = qs.order_by(sort)
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['categories'] = ApplicationCategory.objects.all()
        context['current_category'] = self.request.GET.get('category', '')
        context['current_platform'] = self.request.GET.get('platform', '')
        context['search_query'] = self.request.GET.get('q', '')
        context['current_sort'] = self.request.GET.get('sort', '-created_at')
        context['total_count'] = context['paginator'].count
        return context


class AppDetailView(DetailView):
    model = DesktopApplication
    template_name = 'desktop_apps/app_detail.html'
    context_object_name = 'app'

    def get_queryset(self):
        return DesktopApplication.objects.filter(published=True).select_related(
            'category'
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['screenshots'] = self.object.screenshots.all()
        context['versions'] = self.object.versions.all()[:10]
        context['faqs'] = self.object.faqs.all()
        context['related_apps'] = DesktopApplication.objects.filter(
            category=self.object.category, published=True
        ).exclude(pk=self.object.pk)[:4]
        if self.object.slug in PRIVACY_POLICY_TEMPLATES:
            context['privacy_policy_url'] = reverse(
                'desktop_apps:app_privacy', kwargs={'slug': self.object.slug}
            )

        base_url = f"https://{settings.SITE_DOMAIN}"
        app_url = f"{base_url}{self.object.get_absolute_url()}"
        software = {
            '@type': 'SoftwareApplication',
            'name': self.object.name,
            'description': (
                self.object.meta_description
                or self.object.short_description
                or self.object.description
            )[:300],
            'url': app_url,
            'applicationCategory': 'UtilitiesApplication',
            'operatingSystem': {
                'windows': 'Windows',
                'macos': 'macOS',
                'linux': 'Linux',
                'cross_platform': 'Windows, macOS, Linux',
            }.get(self.object.platform, self.object.get_platform_display()),
            'softwareVersion': self.object.version,
            'downloadUrl': f"{base_url}{reverse('desktop_apps:download_app', args=[self.object.slug])}",
        }
        if self.object.logo:
            software['image'] = f"{base_url}{self.object.logo.url}"
        context['app_json_ld'] = json_ld({
            '@context': 'https://schema.org',
            '@graph': [software],
        })

        breadcrumb_items = [
            ('Home', f'{base_url}/'),
            ('Desktop Apps', f"{base_url}{reverse('desktop_apps:app_list')}"),
        ]
        if self.object.category:
            breadcrumb_items.append((
                self.object.category.name,
                f'{base_url}{self.object.category.get_absolute_url()}',
            ))
        breadcrumb_items.append((self.object.name, app_url))
        context['breadcrumbs_json_ld'] = breadcrumbs_json_ld(breadcrumb_items)
        return context


class AppPrivacyPolicyView(TemplateView):
    """Render the privacy policy for an application, if it has one."""

    app = None

    def get(self, request, *args, **kwargs):
        self.app = get_object_or_404(
            DesktopApplication, slug=kwargs['slug'], published=True
        )
        template = PRIVACY_POLICY_TEMPLATES.get(self.app.slug)
        if not template:
            raise Http404('This application does not have a privacy policy page.')
        self.template_name = template
        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['app'] = self.app
        return context


def download_app(request, slug):
    app = get_object_or_404(DesktopApplication, slug=slug, published=True)

    target_url = app.installer_url or app.zip_url

    if target_url:
        from apps.downloads.models import Download
        from apps.downloads.geolocation import lookup_ip

        ip = get_client_ip(request)
        ua = request.META.get('HTTP_USER_AGENT', '')
        Download.objects.create(
            application=app,
            ip_address=ip,
            user_agent=ua,
            user=request.user if request.user.is_authenticated else None,
            **lookup_ip(ip),
        )
        app.increment_download()
        return redirect(target_url)

    return redirect('desktop_apps:app_detail', slug=slug)


class CategoryAppListView(AppListView):
    def get_queryset(self):
        self.category = get_object_or_404(ApplicationCategory, slug=self.kwargs['slug'])
        qs = DesktopApplication.objects.filter(
            published=True, category=self.category
        ).select_related('category')
        platform = self.request.GET.get('platform')
        if platform:
            qs = qs.filter(platform=platform)
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['category'] = self.category
        return context
