from django.conf import settings
from django.urls import reverse
from django.views.generic import ListView, DetailView
from .models import GraphicDesignProject
from apps.core.utils import breadcrumbs_json_ld, json_ld


class DesignListView(ListView):
    model = GraphicDesignProject
    template_name = 'graphic_design/design_list.html'
    context_object_name = 'designs'
    paginate_by = 12

    def get_queryset(self):
        qs = GraphicDesignProject.objects.filter(published=True)
        category = self.request.GET.get('category')
        search = self.request.GET.get('q')
        sort = self.request.GET.get('sort', '-created_at')

        if category:
            qs = qs.filter(category=category)
        if search:
            qs = qs.filter(name__icontains=search)

        valid_sort = ['-created_at', 'created_at', 'name', '-display_order']
        if sort in valid_sort:
            qs = qs.order_by(sort)
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['search_query'] = self.request.GET.get('q', '')
        context['current_category'] = self.request.GET.get('category', '')
        context['current_sort'] = self.request.GET.get('sort', '-created_at')
        context['total_count'] = context['paginator'].count
        context['categories'] = GraphicDesignProject.CATEGORY_CHOICES
        return context


class DesignDetailView(DetailView):
    model = GraphicDesignProject
    template_name = 'graphic_design/design_detail.html'
    context_object_name = 'design'

    def get_queryset(self):
        return GraphicDesignProject.objects.filter(published=True)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['related_designs'] = GraphicDesignProject.objects.filter(
            published=True
        ).exclude(pk=self.object.pk)[:3]

        base_url = f"https://{settings.SITE_DOMAIN}"
        design_url = f"{base_url}{self.object.get_absolute_url()}"
        design = {
            '@type': 'CreativeWork',
            'name': self.object.name,
            'description': (
                self.object.meta_description
                or self.object.short_description
                or self.object.description
            )[:300],
            'url': design_url,
            'genre': self.object.get_category_display(),
            'creator': {
                '@type': 'Person',
                'name': 'Devallix',
                'url': f'{base_url}/about/',
            },
        }
        if self.object.image:
            design['image'] = f"{base_url}{self.object.image.url}"
        if self.object.project_url:
            design['sameAs'] = self.object.project_url
        context['design_json_ld'] = json_ld({
            '@context': 'https://schema.org',
            '@graph': [design],
        })
        context['breadcrumbs_json_ld'] = breadcrumbs_json_ld([
            ('Home', f'{base_url}/'),
            ('Graphic Design', f"{base_url}{reverse('graphic_design:design_list')}"),
            (self.object.name, design_url),
        ])
        return context
