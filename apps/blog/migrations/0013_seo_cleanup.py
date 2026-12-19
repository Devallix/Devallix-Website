"""Search Console cleanup: noindex thin/duplicate posts, remove spam, fix copy."""

import re

from django.db import migrations
from django.db.models import Q

# The four URLs reported as "Duplicate, Google chose different canonical".
DUPLICATE_SLUGS = {
    'how-ai-is-transforming-healthcare-and-biotechnology-in-2026',
    'the-impact-of-artificial-intelligence-on-business-and-everyday-life-in-2026',
    'best-free-movie-streaming-sites-in-2026-what-to-know-before-watching',
    'top-5-best-anime-streaming-sites-in-2026',
}

_TAG_RE = re.compile(r'<[^>]+>')
_SPACE_RE = r'(?:\s|&nbsp;|&#160;)+'
_INTRO_RE = re.compile(
    r"(?i)(\b(?:we|we'll|we will|let's|lets)\s+(?:explore|look at|check out|discover)\s+)"
    r'(12)(' + _SPACE_RE + r'websites)'
)
_GENERIC_12_RE = re.compile(r'(?i)\b12(' + _SPACE_RE + r')websites\b')


def _word_count(text):
    return len(_TAG_RE.sub(' ', text or '').split())


def noindex_thin_and_duplicate_posts(apps, schema_editor):
    Post = apps.get_model('blog', 'BlogPost')

    # Explicit duplicates plus the two posts that invite copyright/spam penalties.
    risky = Q(slug__in=DUPLICATE_SLUGS)
    risky |= Q(title__icontains='torrent') | Q(slug__icontains='torrent')
    risky |= Q(title__icontains='anime') | Q(slug__icontains='anime')
    Post.objects.filter(risky).update(noindex=True)

    # Directory entries with under 200 words of unique text are thin pages.
    for post in Post.objects.filter(
        category__is_useful_websites_directory=True
    ).only('id', 'content'):
        if _word_count(post.content) < 200:
            Post.objects.filter(pk=post.pk).update(noindex=True)


def delete_spam_comments(apps, schema_editor):
    Comment = apps.get_model('blog', 'Comment')
    spam = (
        Q(body__icontains='aistencilmaker')
        | Q(name__icontains='aistencilmaker')
        | Q(email__icontains='aistencilmaker')
    )
    Comment.objects.filter(spam).delete()


def fix_remote_jobs_intro(apps, schema_editor):
    """Make the intro match the "Top 10" title instead of saying 12."""
    Post = apps.get_model('blog', 'BlogPost')

    for post in Post.objects.all().only('id', 'title', 'content', 'excerpt', 'meta_description'):
        title = (post.title or '').lower()
        is_remote_jobs_post = (
            'top 10' in title
            or 'most visited' in title
            or ('remote' in title and 'job' in title)
        )
        updates = {}

        for field in ('content', 'excerpt', 'meta_description'):
            value = getattr(post, field) or ''
            fixed = _INTRO_RE.sub(r'\g<1>10\g<3>', value)
            if is_remote_jobs_post and fixed == value:
                fixed = _GENERIC_12_RE.sub(r'10\g<1>websites', value)
            if fixed != value:
                updates[field] = fixed

        if is_remote_jobs_post and post.title.lower().startswith('12 websites'):
            updates['title'] = (
                'Top 10 Most Visited Websites in the World to Find Remote Part-Time Jobs'
            )

        if updates:
            Post.objects.filter(pk=post.pk).update(**updates)


def normalize_internal_links(apps, schema_editor):
    """Point internal links at the single canonical host."""
    Post = apps.get_model('blog', 'BlogPost')
    for post in Post.objects.all().only('id', 'content', 'excerpt', 'meta_description'):
        updates = {}
        for field in ('content', 'excerpt', 'meta_description'):
            value = getattr(post, field) or ''
            fixed = value.replace('https://devallix.com', 'https://www.devallix.com')
            fixed = fixed.replace('http://www.devallix.com', 'https://www.devallix.com')
            fixed = fixed.replace('http://devallix.com', 'https://www.devallix.com')
            if fixed != value:
                updates[field] = fixed
        if updates:
            Post.objects.filter(pk=post.pk).update(**updates)


class Migration(migrations.Migration):

    dependencies = [
        ('blog', '0012_blogpost_noindex_alter_comment_is_approved'),
    ]

    operations = [
        migrations.RunPython(noindex_thin_and_duplicate_posts, migrations.RunPython.noop),
        migrations.RunPython(delete_spam_comments, migrations.RunPython.noop),
        migrations.RunPython(fix_remote_jobs_intro, migrations.RunPython.noop),
        migrations.RunPython(normalize_internal_links, migrations.RunPython.noop),
    ]
