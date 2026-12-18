"""Template filters for cleaning imported article and application content."""

import re

import markdown as md
from django import template
from django.utils.html import escape
from django.utils.safestring import mark_safe

from apps.core.seo import robots_content

register = template.Library()

# Tags left behind by AI editing tools, e.g. <Cite refs="...">. Imported
# articles often store the tag HTML-escaped (&lt;Cite .../&gt;).
_CITE_TAG_RE = re.compile(r'</?cite\b[^>]*>', re.IGNORECASE)
_ESCAPED_CITE_RE = re.compile(
    r'&lt;\s*/?\s*cite\b.*?/?&gt;', re.IGNORECASE | re.DOTALL
)
# Internal editorial notes that must never be rendered publicly.
_INTERNAL_NOTE_RE = re.compile(
    r'This document is the source text.*?[ \t]*(?:\r?\n){2,}(?:---[ \t]*(?:\r?\n)+)?',
    re.IGNORECASE | re.DOTALL,
)
_H1_TAG_RE = re.compile(r'<(/?)h1(\s[^>]*)?>', re.IGNORECASE)
_IMG_TAG_RE = re.compile(r'<img\b(?![^>]*\bloading=)', re.IGNORECASE)


def _strip_import_artifacts(html):
    html = _CITE_TAG_RE.sub('', html)
    html = _ESCAPED_CITE_RE.sub('', html)
    html = _INTERNAL_NOTE_RE.sub('', html)
    # Remove whitespace/entities left directly before a removed citation.
    return re.sub(r'(?:&nbsp;|\s){1,}(</p>|</li>)', r'\1', html)


def _demote_h1(html):
    """Keep a single H1 per page: the page title, not a heading in the body."""
    return _H1_TAG_RE.sub(r'<\1h2\2>', html)


@register.filter
def clean_article(html):
    """Clean legacy blog HTML before it is rendered."""
    if not html:
        return ''
    html = _strip_import_artifacts(html)
    html = _demote_h1(html)
    html = _IMG_TAG_RE.sub('<img loading="lazy" decoding="async"', html)
    return mark_safe(html)


SEO_TITLE_MAX = 60


@register.filter
def seo_title(value, fallback=''):
    """Return a usable <title> string.

    Imported SEO titles are sometimes keyword-stuffed (100+ characters), which
    Google truncates and which look spammy in results. Prefer the custom title
    when it is reasonably short, otherwise fall back to the content name.
    """
    value = re.sub(r'\s+', ' ', str(value or '')).strip()
    if value and len(value) <= SEO_TITLE_MAX:
        return value
    return re.sub(r'\s+', ' ', str(fallback or '')).strip()


@register.filter
def markdownify(text):
    """Render admin-authored Markdown (used by desktop app text fields)."""
    if not text:
        return ''
    text = _strip_import_artifacts(text)
    html = md.markdown(text, extensions=['extra', 'sane_lists'])
    return mark_safe(_demote_h1(html))


@register.filter
def robots_meta(is_indexable):
    """Render the robots meta value for an indexable flag."""
    return robots_content(bool(is_indexable))


@register.filter
def obfuscated_email(value):
    """Hide the @ from Cloudflare's email obfuscator.

    Cloudflare rewrites plain-text emails into /cdn-cgi/l/email-protection
    links, which Google then crawls as a 404. Character entities are decoded by
    the browser but are not matched by Cloudflare's email scanner.
    """
    if not value:
        return ''
    return mark_safe(escape(str(value)).replace('@', '&#64;').replace('.', '&#46;'))
