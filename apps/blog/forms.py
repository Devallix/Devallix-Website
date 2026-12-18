import re

from django import forms

from .captcha import get_captcha_question, validate_captcha
from .models import Comment

# Comment bodies are plain text. Any URL (including scheme-less spam domains)
# is rejected so link-dropping bots cannot accumulate backlinks on the site.
_LINK_RE = re.compile(
    r'(?i)\b(?:https?://|www\.|(?:[a-z0-9-]+\.)+(?:com|net|org|io|co|xyz|site|online|info|biz|ai))\b'
)


class CommentForm(forms.ModelForm):
    name = forms.CharField(
        max_length=100,
        required=True,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Your Name or Nickname',
            'autocomplete': 'name',
            'id': 'comment_name_input'
        })
    )
    body = forms.CharField(
        required=True,
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'placeholder': 'Share your thoughts, questions, or feedback...',
            'rows': 4,
            'id': 'comment_body_input'
        })
    )
    website = forms.CharField(
        required=False,
        label='Website (leave blank)',
        widget=forms.TextInput(attrs={
            'autocomplete': 'off', 'tabindex': '-1', 'aria-hidden': 'true',
        }),
    )
    captcha = forms.CharField(
        max_length=10,
        required=True,
        label='Human check',
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Your answer',
            'inputmode': 'numeric',
            'autocomplete': 'off',
            'id': 'comment_captcha_input',
        }),
    )

    class Meta:
        model = Comment
        fields = ['name', 'body']

    def __init__(self, *args, request=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.request = request
        if request is not None:
            self.fields['captcha'].label = get_captcha_question(request)
        # Keep the honeypot out of the visible layout and out of password managers.
        self.fields['website'].widget.attrs.update({'class': 'visually-hidden'})

    def clean_name(self):
        name = self.cleaned_data.get('name', '').strip()
        if len(name) < 2:
            raise forms.ValidationError('Please enter a name with at least 2 characters.')
        if _LINK_RE.search(name):
            raise forms.ValidationError('Links are not allowed in your name.')
        return name

    def clean_body(self):
        body = self.cleaned_data.get('body', '').strip()
        if len(body) < 3:
            raise forms.ValidationError('Comment content must be at least 3 characters long.')
        if _LINK_RE.search(body):
            raise forms.ValidationError('Links and URLs are not allowed in comments.')
        return body

    def clean_website(self):
        if self.cleaned_data.get('website', '').strip():
            raise forms.ValidationError('Comment rejected as spam.')
        return ''

    def clean_captcha(self):
        answer = self.cleaned_data.get('captcha', '')
        if self.request is None or not validate_captcha(self.request, answer):
            raise forms.ValidationError('Incorrect answer to the human check. Please try again.')
        return answer
