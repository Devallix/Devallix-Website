"""Point previously normalized web-project links back to the canonical www host."""

from django.db import migrations


CANONICAL = 'https://www.devallix.com'


def normalize_links(apps, schema_editor):
    Project = apps.get_model('web_projects', 'WebProject')
    for project in Project.objects.exclude(live_demo_url='').only('id', 'live_demo_url'):
        url = project.live_demo_url
        fixed = url.replace('https://devallix.com', CANONICAL)
        fixed = fixed.replace('http://www.devallix.com', CANONICAL)
        fixed = fixed.replace('http://devallix.com', CANONICAL)
        if fixed != url:
            Project.objects.filter(pk=project.pk).update(live_demo_url=fixed)


class Migration(migrations.Migration):

    dependencies = [
        ('web_projects', '0004_noindex_thin_projects'),
    ]

    operations = [
        migrations.RunPython(normalize_links, migrations.RunPython.noop),
    ]
