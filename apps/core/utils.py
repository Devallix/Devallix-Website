import ipaddress
import json


def json_ld(value):
    """Return JSON that is safe to embed directly in a <script> tag."""
    return (
        json.dumps(value, ensure_ascii=False)
        .replace('<', '\\u003c')
        .replace('>', '\\u003e')
        .replace('&', '\\u0026')
    )


def breadcrumbs_json_ld(items):
    """Build a schema.org BreadcrumbList from ``(name, absolute_url)`` pairs."""
    elements = [
        {
            '@type': 'ListItem',
            'position': position,
            'name': name,
            'item': url,
        }
        for position, (name, url) in enumerate(items, start=1)
    ]
    return json_ld({
        '@context': 'https://schema.org',
        '@graph': [{'@type': 'BreadcrumbList', 'itemListElement': elements}],
    })


def get_client_ip(request):
    """Return the visitor's IP address as a string, or None.

    PythonAnywhere terminates requests on a load balancer, so ``REMOTE_ADDR``
    is an internal address. Their proxy puts the real visitor IP in
    ``X-Real-IP`` (https://help.pythonanywhere.com/pages/WebAppClientIPAddresses/).
    We prefer that header, then the first ``X-Forwarded-For`` entry, then
    ``REMOTE_ADDR`` so the same helper works on other hosts and in development.
    """
    candidates = []

    real_ip = request.META.get('HTTP_X_REAL_IP')
    if real_ip:
        candidates.append(real_ip)

    forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if forwarded_for:
        candidates.extend(forwarded_for.split(','))

    candidates.append(request.META.get('REMOTE_ADDR'))

    for candidate in candidates:
        if not candidate:
            continue
        try:
            parsed = ipaddress.ip_address(candidate.strip())
        except ValueError:
            continue
        if parsed.version == 6 and parsed.ipv4_mapped:
            parsed = parsed.ipv4_mapped
        return str(parsed)

    return None
