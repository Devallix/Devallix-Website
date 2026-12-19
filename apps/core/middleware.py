import re
from html.parser import HTMLParser
from io import StringIO

from django.conf import settings
from django.http import HttpResponse, HttpResponsePermanentRedirect
from django.utils.cache import patch_vary_headers


class _HTMLToMarkdown(HTMLParser):
    """Small HTML-to-markdown converter for agent-friendly responses."""

    BLOCK_TAGS = {
        'p', 'div', 'section', 'article', 'main', 'header', 'footer',
        'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'ul', 'ol', 'li',
        'blockquote', 'pre', 'table', 'tr', 'br', 'hr',
    }
    SKIP_TAGS = {'script', 'style', 'noscript', 'svg', 'canvas', 'template'}

    def __init__(self):
        super().__init__()
        self._out = StringIO()
        self._skip_depth = 0
        self._list_stack = []
        self._href = None
        self._link_text = []
        self._in_link = False
        self._in_pre = False
        self._in_title = False
        self._title = []
        self._last_block = False

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag in self.SKIP_TAGS:
            self._skip_depth += 1
            return
        if self._skip_depth:
            return
        attrs = dict(attrs)
        if tag == 'title':
            self._in_title = True
        elif tag in ('h1', 'h2', 'h3', 'h4', 'h5', 'h6'):
            level = int(tag[1])
            self._ensure_block()
            self._out.write('#' * level + ' ')
        elif tag == 'br':
            self._out.write('\n')
        elif tag == 'hr':
            self._ensure_block()
            self._out.write('---\n\n')
        elif tag in ('ul', 'ol'):
            self._list_stack.append(tag)
        elif tag == 'li':
            self._ensure_block()
            indent = '  ' * max(0, len(self._list_stack) - 1)
            prefix = '- ' if not self._list_stack or self._list_stack[-1] == 'ul' else '1. '
            self._out.write(indent + prefix)
        elif tag == 'a':
            self._in_link = True
            self._href = attrs.get('href', '')
            self._link_text = []
        elif tag == 'strong' or tag == 'b':
            self._out.write('**')
        elif tag == 'em' or tag == 'i':
            self._out.write('*')
        elif tag == 'code':
            self._out.write('`')
        elif tag == 'pre':
            self._ensure_block()
            self._out.write('```\n')
            self._in_pre = True
        elif tag == 'blockquote':
            self._ensure_block()
            self._out.write('> ')
        elif tag in ('p', 'div', 'section', 'article', 'main', 'header', 'footer', 'tr', 'table'):
            self._ensure_block()

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag in self.SKIP_TAGS:
            if self._skip_depth:
                self._skip_depth -= 1
            return
        if self._skip_depth:
            return
        if tag == 'title':
            self._in_title = False
        elif tag in ('h1', 'h2', 'h3', 'h4', 'h5', 'h6'):
            self._out.write('\n\n')
            self._last_block = True
        elif tag in ('p', 'div', 'section', 'article', 'main', 'header', 'footer', 'table'):
            self._ensure_block()
        elif tag in ('ul', 'ol'):
            if self._list_stack:
                self._list_stack.pop()
            self._out.write('\n')
            self._last_block = True
        elif tag == 'li':
            self._out.write('\n')
        elif tag == 'a':
            text = ''.join(self._link_text).strip()
            href = (self._href or '').strip()
            if self._in_link:
                # link text was already buffered; write it now
                pass
            if href and text:
                if href.startswith('/') and not href.startswith('//'):
                    # keep relative as-is
                    pass
                self._out.write(f'[{text}]({href})')
            elif text:
                self._out.write(text)
            self._in_link = False
            self._href = None
            self._link_text = []
        elif tag == 'strong' or tag == 'b':
            self._out.write('**')
        elif tag == 'em' or tag == 'i':
            self._out.write('*')
        elif tag == 'code':
            self._out.write('`')
        elif tag == 'pre':
            self._out.write('\n```\n\n')
            self._in_pre = False
            self._last_block = True
        elif tag == 'blockquote':
            self._out.write('\n\n')
            self._last_block = True

    def handle_data(self, data):
        if self._in_title:
            self._title.append(data)
        if self._skip_depth:
            return
        if self._in_link:
            self._link_text.append(data)
            return
        if self._in_pre:
            self._out.write(data)
            return
        text = re.sub(r'\s+', ' ', data)
        if not text.strip():
            # preserve single space between inline elements
            if not self._last_block:
                current = self._out.getvalue()
                if current and not current.endswith((' ', '\n', '`', '*')):
                    self._out.write(' ')
            return
        self._out.write(text)
        self._last_block = False

    def _ensure_block(self):
        value = self._out.getvalue()
        if value and not value.endswith('\n\n'):
            if value.endswith('\n'):
                self._out.write('\n')
            else:
                self._out.write('\n\n')
        self._last_block = True

    def get_markdown(self):
        text = self._out.getvalue()
        # collapse excessive blank lines
        text = re.sub(r'\n{3,}', '\n\n', text)
        # clean up spaces before punctuation artifacts
        text = re.sub(r'[ \t]+\n', '\n', text)
        return text.strip() + '\n'

    def get_title(self):
        return ''.join(self._title).strip()


def _accepts_markdown(request):
    """Return True when the request prefers text/markdown over HTML."""
    accept = request.META.get('HTTP_ACCEPT', '')
    if 'text/markdown' not in accept:
        return False
    # Simple q-value aware preference check.
    # If text/markdown is present and not explicitly q=0, prefer it when
    # the client asks for it (common for agent clients).
    parts = []
    for raw in accept.split(','):
        raw = raw.strip()
        if not raw:
            continue
        media = raw
        q = 1.0
        if ';' in raw:
            media, *params = [p.strip() for p in raw.split(';')]
            for p in params:
                if p.startswith('q='):
                    try:
                        q = float(p[2:])
                    except ValueError:
                        q = 1.0
        parts.append((media.lower(), q))
    md_q = max((q for m, q in parts if m == 'text/markdown' or m == 'text/*'), default=0)
    html_q = max((q for m, q in parts if m == 'text/html' or m == '*/*'), default=0)
    if md_q <= 0:
        return False
    # Serve markdown when explicitly requested at equal-or-higher preference.
    return md_q >= html_q and 'text/markdown' in accept.lower()


def _html_to_markdown(html, request=None):
    parser = _HTMLToMarkdown()
    try:
        parser.feed(html)
        parser.close()
    except Exception:
        # Fallback: naive tag strip
        text = re.sub(r'<script[\s\S]*?</script>', '', html, flags=re.I)
        text = re.sub(r'<style[\s\S]*?</style>', '', text, flags=re.I)
        text = re.sub(r'<[^>]+>', ' ', text)
        text = re.sub(r'\s+', ' ', text).strip()
        return text + '\n'

    md = parser.get_markdown()
    title = parser.get_title()
    if title and not md.startswith('# '):
        md = f'# {title}\n\n{md}'
    if request is not None:
        md = f"Source: {request.build_absolute_uri()}\n\n{md}"
    return md


class MarkdownNegotiationMiddleware:
    """Return markdown when clients request Accept: text/markdown.

    HTML remains the default for browsers and other clients.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        patch_vary_headers(response, ('Accept',))

        if request.method not in ('GET', 'HEAD'):
            return response
        if not _accepts_markdown(request):
            return response

        content_type = response.get('Content-Type', '')
        if 'text/html' not in content_type:
            return response
        if response.status_code != 200:
            return response
        if not hasattr(response, 'content'):
            return response

        charset = response.charset or 'utf-8'
        try:
            html = response.content.decode(charset, errors='replace')
        except Exception:
            return response

        markdown = _html_to_markdown(html, request=request)
        md_response = HttpResponse(markdown, content_type='text/markdown; charset=utf-8')
        md_response['Vary'] = response.get('Vary', 'Accept')
        patch_vary_headers(md_response, ('Accept',))
        md_response['X-Content-Negotiated'] = 'text/markdown'
        # Preserve key headers that may be set by other middleware.
        for header in ('Link', 'Cache-Control', 'X-Robots-Tag'):
            if header in response:
                md_response[header] = response[header]
        return md_response


class CanonicalHostRedirectMiddleware:
    """301-redirect http and bare-domain traffic to https://www.devallix.com.

    Search Console reports four canonical duplicates because the same page was
    reachable on http, https, www and non-www. Serving one canonical form keeps
    link equity from being split between those variants. Safe methods only are
    redirected so form submissions are never silently downgraded to a GET.
    """

    SAFE_METHODS = ('GET', 'HEAD', 'OPTIONS')
    LOCAL_HOSTS = {'localhost', '127.0.0.1', '::1', 'testserver'}

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.method in self.SAFE_METHODS and self.needs_redirect(request):
            target = f'https://{self.canonical_domain}{request.get_full_path()}'
            return HttpResponsePermanentRedirect(target)
        return self.get_response(request)

    @property
    def canonical_domain(self):
        domain = getattr(settings, 'SITE_DOMAIN', 'www.devallix.com').lower().strip('/')
        return domain if domain.startswith('www.') else f'www.{domain}'

    def needs_redirect(self, request):
        from urllib.parse import urlsplit

        try:
            host = (urlsplit('//' + request.get_host()).hostname or '').lower()
        except Exception:
            return False

        if host in self.LOCAL_HOSTS or host.endswith('.localhost'):
            return False

        canonical = self.canonical_domain
        bare_domain = canonical.removeprefix('www.')
        if host not in (canonical, bare_domain):
            # Other hosts (e.g. a separate app subdomain) are not ours to rewrite.
            return False
        if settings.DEBUG:
            return False
        return (not request.is_secure()) or host != canonical


class LinkHeaderMiddleware:
    """Add RFC 8288 Link headers for agent discovery on the homepage."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if request.path == '/':
            base = f"https://{request.get_host()}"
            links = [
                f'<{base}/.well-known/api-catalog>; rel="api-catalog"',
                f'<{base}/openapi.json>; rel="service-desc"; type="application/json"',
                f'<{base}/api/docs/>; rel="service-doc"',
                f'<{base}/llms.txt>; rel="describedby"; type="text/plain"',
            ]
            existing = response.get('Link')
            if existing:
                response['Link'] = existing + ', ' + ', '.join(links)
            else:
                response['Link'] = ', '.join(links)
        return response
