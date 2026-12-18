"""Shared SEO helpers for canonical and indexability decisions."""

import re

from django.utils.html import strip_tags

# Google treats pages with very little unique text as low quality. Detail pages
# below this threshold are "noindex, follow" and are left out of the sitemap.
THIN_CONTENT_WORD_LIMIT = 200

INDEX_ROBOTS = 'index, follow, max-image-preview:large, max-snippet:-1'
NOINDEX_ROBOTS = 'noindex, follow'

_WORD_RE = re.compile(r"\b[\w'-]+\b")


def unique_word_count(*values):
    """Count words across text values after removing HTML/markdown noise."""
    text = ' '.join(str(value) for value in values if value)
    text = strip_tags(text)
    text = re.sub(r'[#*_>`~\[\]()!|]+', ' ', text)
    return len(_WORD_RE.findall(text))


def is_thin_content(*values):
    """Return True when the supplied text has under 200 unique words."""
    return unique_word_count(*values) < THIN_CONTENT_WORD_LIMIT


def robots_content(is_indexable):
    """Return the robots meta value for a page."""
    return INDEX_ROBOTS if is_indexable else NOINDEX_ROBOTS
