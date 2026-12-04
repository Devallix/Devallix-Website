"""Best-effort IP geolocation for tracked downloads.

We use the free ipwho.is endpoint (no API key, 1,000 requests/day). Lookups
are cached per IP and fail open: a slow or unavailable service must never
block a visitor's download.
"""

import ipaddress
import json
import logging
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from django.conf import settings
from django.core.cache import cache

logger = logging.getLogger(__name__)

DEFAULT_API_URL = 'https://ipwho.is/{ip}'
DEFAULT_TIMEOUT = 2.0
DEFAULT_CACHE_SECONDS = 60 * 60 * 24
FIELDS = 'success,country,country_code,region,city'


def _is_public(ip_address):
    try:
        return ipaddress.ip_address(ip_address).is_global
    except ValueError:
        return False


def lookup_ip(ip_address):
    """Return a dict of location fields for a public IP, or an empty dict."""
    if not ip_address or not _is_public(ip_address):
        return {}

    cache_seconds = getattr(
        settings, 'GEOIP_CACHE_SECONDS', DEFAULT_CACHE_SECONDS
    )
    cache_key = f'downloads:geoip:{ip_address}'
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    api_url = getattr(settings, 'GEOIP_API_URL', DEFAULT_API_URL)
    timeout = getattr(settings, 'GEOIP_TIMEOUT', DEFAULT_TIMEOUT)
    url = f"{api_url.format(ip=quote(ip_address))}?fields={FIELDS}"

    result = {}
    resolved = False
    try:
        request = Request(url, headers={'User-Agent': 'Devallix-Portfolio/1.0'})
        with urlopen(request, timeout=timeout) as response:
            payload = json.load(response)
        if payload.get('success'):
            result = {
                'country': (payload.get('country') or '').strip(),
                'country_code': (payload.get('country_code') or '').strip().upper(),
                'region': (payload.get('region') or '').strip(),
                'city': (payload.get('city') or '').strip(),
            }
            resolved = True
    except (HTTPError, URLError, TimeoutError, ValueError, OSError) as exc:
        logger.info('Geolocation lookup failed for %s: %s', ip_address, exc)

    # Retry failed lookups sooner (e.g. a transient rate limit) while caching
    # real results for the full configured period.
    cache.set(
        cache_key,
        result,
        cache_seconds if resolved else min(cache_seconds, 600),
    )
    return result
