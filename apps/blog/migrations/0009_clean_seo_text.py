"""Normalise SEO text fields that were imported with Markdown/HTML markup."""

import re

from django.db import migrations

_TAG_RE = re.compile(r'<[^>]+>')
_EMPHASIS_RE = re.compile(r'(\*\*|__|\*|_|`)')
_SPACE_RE = re.compile(r'\s+')


def _plain(value):
    if not value:
        return value
    value = _TAG_RE.sub(' ', value)
    value = _EMPHASIS_RE.sub('', value)
    return _SPACE_RE.sub(' ', value).strip()


def forwards(apps, schema_editor):
    models = [
        apps.get_model('blog', 'BlogPost'),
        apps.get_model('desktop_apps', 'DesktopApplication'),
        apps.get_model('mobile_apps', 'MobileApp'),
        apps.get_model('web_projects', 'WebProject'),
        apps.get_model('graphic_design', 'GraphicDesignProject'),
    ]
    for model in models:
        for obj in model.objects.all():
            changed = []
            for field in ('meta_title', 'meta_description'):
                old = getattr(obj, field)
                new = _plain(old)
                if new != old:
                    setattr(obj, field, new)
                    changed.append(field)
            if changed:
                obj.save(update_fields=changed)


class Migration(migrations.Migration):

    dependencies = [
        ('blog', '0008_fix_seo_content'),
    ]

    operations = [
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]
