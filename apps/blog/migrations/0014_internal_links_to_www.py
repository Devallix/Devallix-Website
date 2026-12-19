"""Point previously normalized internal links back to the canonical www host."""

from django.db import migrations


CANONICAL = 'https://www.devallix.com'


def normalize_links(apps, schema_editor):
    Post = apps.get_model('blog', 'BlogPost')
    for post in Post.objects.all().only('id', 'content', 'excerpt', 'meta_description'):
        updates = {}
        for field in ('content', 'excerpt', 'meta_description'):
            value = getattr(post, field) or ''
            fixed = value.replace('https://devallix.com', CANONICAL)
            fixed = fixed.replace('http://www.devallix.com', CANONICAL)
            fixed = fixed.replace('http://devallix.com', CANONICAL)
            if fixed != value:
                updates[field] = fixed
        if updates:
            Post.objects.filter(pk=post.pk).update(**updates)


class Migration(migrations.Migration):

    dependencies = [
        ('blog', '0013_seo_cleanup'),
    ]

    operations = [
        migrations.RunPython(normalize_links, migrations.RunPython.noop),
    ]
