from django.conf import settings
from django.urls import reverse
from django.views.generic import ListView, DetailView
from apps.core.utils import breadcrumbs_json_ld, json_ld
from .models import MobileApp


class MobileAppListView(ListView):
    model = MobileApp
    template_name = 'mobile_apps/app_list.html'
    context_object_name = 'apps'
    paginate_by = 12

    def get_queryset(self):
        qs = MobileApp.objects.filter(status='completed')
        platform = self.request.GET.get('platform')
        search = self.request.GET.get('q')
        sort = self.request.GET.get('sort', '-created_at')

        if platform:
            qs = qs.filter(platform=platform)
        if search:
            qs = qs.filter(name__icontains=search)

        valid_sort = ['-created_at', 'created_at', 'name', '-display_order']
        if sort in valid_sort:
            qs = qs.order_by(sort)
        return qs.prefetch_related('technologies')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['search_query'] = self.request.GET.get('q', '')
        context['current_platform'] = self.request.GET.get('platform', '')
        context['current_sort'] = self.request.GET.get('sort', '-created_at')
        context['total_count'] = context['paginator'].count
        return context


class MobileAppDetailView(DetailView):
    model = MobileApp
    template_name = 'mobile_apps/app_detail.html'
    context_object_name = 'app'

    def get_queryset(self):
        return MobileApp.objects.filter(status='completed').prefetch_related('technologies')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['related_apps'] = MobileApp.objects.filter(
            status='completed'
        ).exclude(pk=self.object.pk).prefetch_related('technologies')[:3]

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
            'applicationCategory': 'MobileApplication',
            'operatingSystem': self.object.get_platform_display(),
            'softwareVersion': self.object.version,
        }
        download_url = self.object.play_store_url or self.object.app_store_url
        if download_url:
            software['downloadUrl'] = download_url
        if self.object.logo:
            software['image'] = f"{base_url}{self.object.logo.url}"
        context['app_json_ld'] = json_ld({
            '@context': 'https://schema.org',
            '@graph': [software],
        })
        context['breadcrumbs_json_ld'] = breadcrumbs_json_ld([
            ('Home', f'{base_url}/'),
            ('Mobile Apps', f"{base_url}{reverse('mobile_apps:app_list')}"),
            (self.object.name, app_url),
        ])
        return context
