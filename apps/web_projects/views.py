from django.conf import settings
from django.urls import reverse
from django.views.generic import ListView, DetailView
from .models import WebProject
from apps.portfolio.models import Technology
from apps.core.utils import breadcrumbs_json_ld, json_ld


class ProjectListView(ListView):
    model = WebProject
    template_name = 'web_projects/project_list.html'
    context_object_name = 'projects'
    paginate_by = 12

    def get_queryset(self):
        qs = WebProject.objects.filter(status='completed')
        tech = self.request.GET.get('tech')
        search = self.request.GET.get('q')
        sort = self.request.GET.get('sort', '-created_at')

        if tech:
            qs = qs.filter(technologies__slug=tech)
        if search:
            qs = qs.filter(name__icontains=search)

        valid_sort = ['-created_at', 'created_at', 'name', '-display_order']
        if sort in valid_sort:
            qs = qs.order_by(sort)
        return qs.prefetch_related('technologies')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['selected_tech'] = self.request.GET.get('tech', '')
        context['search_query'] = self.request.GET.get('q', '')
        context['current_sort'] = self.request.GET.get('sort', '-created_at')
        context['total_count'] = context['paginator'].count
        context['technologies'] = Technology.objects.all()
        return context


class ProjectDetailView(DetailView):
    model = WebProject
    template_name = 'web_projects/project_detail.html'
    context_object_name = 'project'

    def get_queryset(self):
        return WebProject.objects.filter(status='completed').prefetch_related('technologies', 'images')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['project_images'] = self.object.images.all()
        context['related_projects'] = WebProject.objects.filter(
            status='completed'
        ).exclude(pk=self.object.pk).prefetch_related('technologies')[:3]

        base_url = f"https://{settings.SITE_DOMAIN}"
        project_url = f"{base_url}{self.object.get_absolute_url()}"
        project = {
            '@type': 'SoftwareApplication',
            'name': self.object.name,
            'description': (
                self.object.meta_description
                or self.object.short_description
                or self.object.description
            )[:300],
            'url': project_url,
            'applicationCategory': 'WebApplication',
            'operatingSystem': 'Any',
        }
        if self.object.image:
            project['image'] = f"{base_url}{self.object.image.url}"
        if self.object.live_demo_url:
            project['sameAs'] = self.object.live_demo_url
        context['project_json_ld'] = json_ld({
            '@context': 'https://schema.org',
            '@graph': [project],
        })
        context['breadcrumbs_json_ld'] = breadcrumbs_json_ld([
            ('Home', f'{base_url}/'),
            ('Web Apps', f"{base_url}{reverse('web_projects:project_list')}"),
            (self.object.name, project_url),
        ])
        return context
