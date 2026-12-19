"""Noindex stub portfolio detail pages with under 200 words of text."""

import re

from django.db import migrations

_TAG_RE = re.compile(r'<[^>]+>')


def noindex_thin_projects(apps, schema_editor):
    Project = apps.get_model('web_projects', 'WebProject')
    for project in Project.objects.all().only('id', 'description', 'short_description'):
        text = _TAG_RE.sub(' ', (project.description or '') + ' ' + (project.short_description or ''))
        if len(text.split()) < 200:
            Project.objects.filter(pk=project.pk).update(noindex=True)


def normalize_internal_links(apps, schema_editor):
    Project = apps.get_model('web_projects', 'WebProject')
    for project in Project.objects.exclude(live_demo_url='').only('id', 'live_demo_url'):
        url = project.live_demo_url
        fixed = url.replace('https://devallix.com', 'https://www.devallix.com')
        fixed = fixed.replace('http://www.devallix.com', 'https://www.devallix.com')
        fixed = fixed.replace('http://devallix.com', 'https://www.devallix.com')
        if fixed != url:
            Project.objects.filter(pk=project.pk).update(live_demo_url=fixed)


class Migration(migrations.Migration):

    dependencies = [
        ('web_projects', '0003_webproject_noindex'),
    ]

    operations = [
        migrations.RunPython(noindex_thin_projects, migrations.RunPython.noop),
        migrations.RunPython(normalize_internal_links, migrations.RunPython.noop),
    ]
