"""Clean imported content and fix the Artificial Intelligence category.

The old catalogue contained AI-editor artefacts (``<Cite refs=...>`` tags and
an internal source note) as well as a misspelled category name and slug. The
templates also strip these at render time, but the stored copy is what powers
search, excerpts and feeds, so it is repaired here as well.
"""

import re

from django.db import migrations

_CITE_TAG_RE = re.compile(r'</?cite\b[^>]*>', re.IGNORECASE)
_ESCAPED_CITE_RE = re.compile(
    r'&lt;\s*/?\s*cite\b.*?/?&gt;', re.IGNORECASE | re.DOTALL
)
_INTERNAL_NOTE_RE = re.compile(
    r'This document is the source text.*?[ \t]*(?:\r?\n){2,}(?:---[ \t]*(?:\r?\n)+)?',
    re.IGNORECASE | re.DOTALL,
)
_LEFTOVER_ENTITY_RE = re.compile(r'(?:&nbsp;|\s){1,}(</p>|</li>)', re.IGNORECASE)

OLD_SLUG = 'artificial-inteligence'
NEW_SLUG = 'artificial-intelligence'
NEW_NAME = 'Artificial Intelligence'


def _clean(value):
    if not value or not isinstance(value, str):
        return value
    value = _CITE_TAG_RE.sub('', value)
    value = _ESCAPED_CITE_RE.sub('', value)
    value = _INTERNAL_NOTE_RE.sub('', value)
    return _LEFTOVER_ENTITY_RE.sub(r'\1', value)


def forwards(apps, schema_editor):
    BlogPost = apps.get_model('blog', 'BlogPost')
    BlogCategory = apps.get_model('blog', 'BlogCategory')
    DesktopApplication = apps.get_model('desktop_apps', 'DesktopApplication')
    MobileApp = apps.get_model('mobile_apps', 'MobileApp')
    WebProject = apps.get_model('web_projects', 'WebProject')
    GraphicDesignProject = apps.get_model('graphic_design', 'GraphicDesignProject')

    for post in BlogPost.objects.all():
        cleaned = _clean(post.content)
        if cleaned != post.content:
            post.content = cleaned
            post.save(update_fields=['content'])

    app_fields = ('description', 'minimum_requirements', 'installation_instructions')
    for app in DesktopApplication.objects.all():
        changed = []
        for field in app_fields:
            cleaned = _clean(getattr(app, field))
            if cleaned != getattr(app, field):
                setattr(app, field, cleaned)
                changed.append(field)
        if changed:
            app.save(update_fields=changed)

    for model in (MobileApp, WebProject, GraphicDesignProject):
        for obj in model.objects.all():
            cleaned = _clean(obj.description)
            if cleaned != obj.description:
                obj.description = cleaned
                obj.save(update_fields=['description'])

    old_categories = BlogCategory.objects.filter(slug=OLD_SLUG)
    target = BlogCategory.objects.filter(slug=NEW_SLUG).first()
    if old_categories.exists():
        if target:
            for category in old_categories:
                BlogPost.objects.filter(category=category).update(category=target)
                category.subcategories.update(category=target)
                category.delete()
        else:
            for category in old_categories:
                category.name = NEW_NAME
                category.slug = NEW_SLUG
                category.save(update_fields=['name', 'slug'])

    # Present the author as the brand instead of "Dev allix".
    User = apps.get_model('accounts', 'User')
    for user in User.objects.all():
        if (
            user.first_name.strip().lower() == 'dev'
            and user.last_name.strip().lower() == 'allix'
        ):
            user.first_name = 'Devallix'
            user.last_name = ''
            user.save(update_fields=['first_name', 'last_name'])


class Migration(migrations.Migration):

    dependencies = [
        ('blog', '0007_blogpost_blog_post_status_published_idx_and_more'),
        ('desktop_apps', '0001_initial'),
        ('mobile_apps', '0001_initial'),
        ('web_projects', '0001_initial'),
        ('graphic_design', '0001_initial'),
        ('accounts', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]
