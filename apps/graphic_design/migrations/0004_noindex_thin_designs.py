"""Noindex logo/placeholder detail pages with under 200 words of text."""

import re

from django.db import migrations

_TAG_RE = re.compile(r'<[^>]+>')


def noindex_thin_designs(apps, schema_editor):
    Design = apps.get_model('graphic_design', 'GraphicDesignProject')
    for design in Design.objects.all().only('id', 'description', 'short_description'):
        text = _TAG_RE.sub(' ', (design.description or '') + ' ' + (design.short_description or ''))
        if len(text.split()) < 200:
            Design.objects.filter(pk=design.pk).update(noindex=True)


class Migration(migrations.Migration):

    dependencies = [
        ('graphic_design', '0003_graphicdesignproject_noindex'),
    ]

    operations = [
        migrations.RunPython(noindex_thin_designs, migrations.RunPython.noop),
    ]
