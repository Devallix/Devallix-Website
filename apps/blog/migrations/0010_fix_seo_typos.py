"""Correct small copy errors found during the SEO content audit."""

from django.db import migrations

REPLACEMENTS = (
    ('Desgin', 'Design'),
)


def forwards(apps, schema_editor):
    GraphicDesignProject = apps.get_model('graphic_design', 'GraphicDesignProject')
    for project in GraphicDesignProject.objects.all():
        changed = []
        for field in ('meta_title', 'meta_description'):
            old = getattr(project, field) or ''
            new = old
            for wrong, right in REPLACEMENTS:
                new = new.replace(wrong, right)
            if new != old:
                setattr(project, field, new)
                changed.append(field)
        if changed:
            project.save(update_fields=changed)


class Migration(migrations.Migration):

    dependencies = [
        ('blog', '0009_clean_seo_text'),
        ('graphic_design', '0002_graphicdesignproject_design_pub_featured_idx'),
    ]

    operations = [
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]
