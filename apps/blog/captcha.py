"""Tiny session-backed human check for anonymous comments.

No external service or API key is required: the sum changes per session and is
checked server-side. Bots that simply post name/body cannot pass it.
"""

import random

CAPTCHA_SESSION_KEY = 'blog_comment_captcha'


def get_captcha_question(request):
    """Return the current question, creating one for the session if needed."""
    data = request.session.get(CAPTCHA_SESSION_KEY)
    if not (isinstance(data, (list, tuple)) and len(data) == 3):
        a, b = random.randint(1, 9), random.randint(1, 9)
        data = [a, b, a + b]
        request.session[CAPTCHA_SESSION_KEY] = data
    return f'What is {data[0]} + {data[1]}?'


def validate_captcha(request, answer):
    """Validate and consume the answer so it cannot be replayed."""
    data = request.session.pop(CAPTCHA_SESSION_KEY, None)
    if not (isinstance(data, (list, tuple)) and len(data) == 3):
        return False
    try:
        return int(str(answer or '').strip()) == int(data[2])
    except (TypeError, ValueError):
        return False
