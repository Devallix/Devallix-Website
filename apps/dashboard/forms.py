from django import forms
from django.template.loader import render_to_string
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout, LayoutObject, Row, Column, Field, Submit, HTML, Div, ButtonHolder
from PIL import Image
from apps.desktop_apps.models import DesktopApplication, ApplicationVersion, ApplicationCategory, Screenshot, MAX_SCREENSHOTS
from apps.web_projects.models import WebProject, ProjectImage, MAX_PROJECT_IMAGES
from apps.mobile_apps.models import MobileApp
from apps.graphic_design.models import GraphicDesignProject
from apps.portfolio.models import Skill, SkillCategory
from apps.blog.models import BlogPost, BlogCategory, BlogSubCategory
from apps.testimonials.models import Testimonial
from apps.core.models import SiteSettings


class DisplayOrderMixin:
    """Make display_order optional and default it to 0 for new objects."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        field = self.fields.get('display_order')
        if field is not None:
            field.required = False
            if not self.instance.pk:
                field.initial = 0

    def clean_display_order(self):
        return self.cleaned_data.get('display_order') or 0


class MultipleFileInput(forms.FileInput):
    allow_multiple_selected = True


class MultipleScreenshotField(forms.FileField):
    """FileField that accepts multiple uploaded images as a list."""

    def to_python(self, data):
        if not data:
            return []
        files = data if isinstance(data, (list, tuple)) else [data]
        return [super().to_python(item) for item in files]


class AppForm(forms.ModelForm):
    screenshots = MultipleScreenshotField(
        required=False,
        label='Upload screenshots',
        widget=MultipleFileInput(attrs={
            'class': 'form-control',
            'accept': 'image/*',
        }),
        help_text=f'Select one or more images. A desktop app can have at most {MAX_SCREENSHOTS} screenshots in total.',
    )

    class Meta:
        model = DesktopApplication
        fields = [
            'name', 'category', 'short_description', 'description', 'version',
            'platform', 'license_type', 'file_size', 'release_date',
            'minimum_requirements', 'installation_instructions', 'logo', 'banner',
            'installer_url', 'zip_url', 'website_url', 'github_url', 'video_url',
            'microsoft_store_available', 'microsoft_store_coming_soon',
            'featured', 'published', 'meta_title', 'meta_description', 'noindex',
        ]
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'short_description': forms.TextInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
            'version': forms.TextInput(attrs={'class': 'form-control'}),
            'file_size': forms.TextInput(attrs={'class': 'form-control'}),
            'release_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'minimum_requirements': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'installation_instructions': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'website_url': forms.URLInput(attrs={'class': 'form-control'}),
            'github_url': forms.URLInput(attrs={'class': 'form-control'}),
            'video_url': forms.URLInput(attrs={'class': 'form-control', 'placeholder': 'https://www.youtube.com/watch?v=...'}),
            'meta_title': forms.TextInput(attrs={'class': 'form-control'}),
            'meta_description': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
            'category': forms.Select(attrs={'class': 'form-select'}),
            'platform': forms.Select(attrs={'class': 'form-select'}),
            'license_type': forms.Select(attrs={'class': 'form-select'}),
            'logo': forms.ClearableFileInput(attrs={'class': 'form-control'}),
            'banner': forms.ClearableFileInput(attrs={'class': 'form-control'}),
            'installer_url': forms.URLInput(attrs={'class': 'form-control', 'placeholder': 'https://github.com/you/app/releases/download/v1.0.0/app-setup.exe'}),
            'zip_url': forms.URLInput(attrs={'class': 'form-control', 'placeholder': 'https://github.com/you/app/archive/refs/tags/v1.0.0.zip'}),
            'featured': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'published': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'microsoft_store_available': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'microsoft_store_coming_soon': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }
        labels = {
            'installer_url': 'Installer file URL',
            'zip_url': 'ZIP file URL',
            'video_url': 'App video URL',
            'microsoft_store_available': 'Available on Microsoft Store',
            'microsoft_store_coming_soon': 'Coming soon to Microsoft Store',
        }

    def get_screenshot_deletions(self):
        values = self.data.getlist('delete_screenshots') if hasattr(self.data, 'getlist') else []
        ids = []
        for value in values:
            try:
                ids.append(int(value))
            except (TypeError, ValueError):
                continue
        if not self.instance.pk or not ids:
            return Screenshot.objects.none()
        return self.instance.screenshots.filter(pk__in=ids)

    def clean_screenshots(self):
        files = self.files.getlist('screenshots') if hasattr(self.files, 'getlist') else []
        if len(files) > MAX_SCREENSHOTS:
            raise forms.ValidationError(
                f'Select at most {MAX_SCREENSHOTS} screenshots at a time.'
            )
        for uploaded in files:
            try:
                with Image.open(uploaded) as image:
                    image.verify()
            except Exception:
                raise forms.ValidationError('Each screenshot must be a valid image file.')
            uploaded.seek(0)
        return files

    def clean(self):
        cleaned_data = super().clean()
        if cleaned_data.get('microsoft_store_available'):
            cleaned_data['microsoft_store_coming_soon'] = False
        if self.errors:
            return cleaned_data
        existing = self.instance.screenshots.count() if self.instance.pk else 0
        remaining = existing - self.get_screenshot_deletions().count()
        new_files = len(cleaned_data.get('screenshots') or [])
        if remaining + new_files > MAX_SCREENSHOTS:
            self.add_error(
                'screenshots',
                f'A desktop app can have at most {MAX_SCREENSHOTS} screenshots. '
                'Remove existing screenshots or upload fewer new ones.',
            )
        return cleaned_data

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_method = 'post'
        self.helper.form_enctype = 'multipart/form-data'
        self.helper.layout = Layout(
            Row(
                Column('name', css_class='col-md-8'),
                Column('version', css_class='col-md-4'),
            ),
            Row(
                Column('category', css_class='col-md-6'),
                Column('platform', css_class='col-md-3'),
                Column('license_type', css_class='col-md-3'),
            ),
            'short_description',
            'description',
            Row(
                Column('file_size', css_class='col-md-6'),
                Column('release_date', css_class='col-md-6'),
            ),
            HTML('<hr class="my-4" style="border-color:var(--border-color);">'),
            HTML('<h6 class="fw-bold mb-3" style="color:var(--accent);"><i class="fas fa-image me-2"></i>Media</h6>'),
            Row(
                Column('logo', css_class='col-md-6'),
                Column('banner', css_class='col-md-6'),
            ),
            HTML('<hr class="my-4" style="border-color:var(--border-color);">'),
            HTML('<h6 class="fw-bold mb-3" style="color:var(--accent);"><i class="fas fa-images me-2"></i>Screenshots</h6>'),
            ExistingDesktopScreenshots(),
            Field('screenshots'),
            HTML('<hr class="my-4" style="border-color:var(--border-color);">'),
            HTML('<h6 class="fw-bold mb-3" style="color:var(--accent);"><i class="fas fa-download me-2"></i>Download Files</h6>'),
            Row(
                Column('installer_url', css_class='col-md-6'),
                Column('zip_url', css_class='col-md-6'),
            ),
            HTML('<hr class="my-4" style="border-color:var(--border-color);">'),
            HTML('<h6 class="fw-bold mb-3" style="color:var(--accent);"><i class="fas fa-cog me-2"></i>Requirements & Installation</h6>'),
            'minimum_requirements',
            'installation_instructions',
            HTML('<hr class="my-4" style="border-color:var(--border-color);">'),
            HTML('<h6 class="fw-bold mb-3" style="color:var(--accent);"><i class="fas fa-link me-2"></i>Links</h6>'),
            Row(
                Column('website_url', css_class='col-md-6'),
                Column('github_url', css_class='col-md-6'),
            ),
            Row(
                Column('video_url', css_class='col-md-6'),
            ),
            HTML('<hr class="my-4" style="border-color:var(--border-color);">'),
            HTML('<h6 class="fw-bold mb-3" style="color:var(--accent);"><i class="fab fa-windows me-2"></i>Microsoft Store</h6>'),
            Row(
                Column('microsoft_store_available', css_class='col-md-6'),
                Column('microsoft_store_coming_soon', css_class='col-md-6'),
            ),
            HTML('<hr class="my-4" style="border-color:var(--border-color);">'),
            HTML('<h6 class="fw-bold mb-3" style="color:var(--accent);"><i class="fas fa-cog me-2"></i>Settings</h6>'),
            Row(
                Column('featured', css_class='col-auto'),
                Column('published', css_class='col-auto'),
            ),
            HTML('<hr class="my-4" style="border-color:var(--border-color);">'),
            HTML('<h6 class="fw-bold mb-3" style="color:var(--accent);"><i class="fas fa-search me-2"></i>SEO</h6>'),
            'meta_title',
            'meta_description',
            'noindex',
            ButtonHolder(
                Submit('submit', 'Save Application', css_class='btn btn-accent mt-3')
            ),
        )


class VersionForm(forms.ModelForm):
    class Meta:
        model = ApplicationVersion
        fields = [
            'version_number', 'release_date', 'changes', 'release_notes',
            'installer_url', 'zip_url', 'file_size', 'is_current',
        ]
        widgets = {
            'version_number': forms.TextInput(attrs={'class': 'form-control'}),
            'release_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'changes': forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
            'release_notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'installer_url': forms.URLInput(attrs={'class': 'form-control', 'placeholder': 'https://...'}),
            'zip_url': forms.URLInput(attrs={'class': 'form-control', 'placeholder': 'https://...'}),
            'file_size': forms.TextInput(attrs={'class': 'form-control'}),
            'is_current': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }
        labels = {
            'installer_url': 'Installer file URL',
            'zip_url': 'ZIP file URL',
            'is_current': 'Set as current version',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_method = 'post'
        self.helper.form_enctype = 'multipart/form-data'
        self.helper.layout = Layout(
            Row(
                Column('version_number', css_class='col-md-6'),
                Column('release_date', css_class='col-md-6'),
            ),
            'changes',
            'release_notes',
            Row(
                Column('file_size', css_class='col-md-4'),
                Column('installer_url', css_class='col-md-4'),
                Column('zip_url', css_class='col-md-4'),
            ),
            Row(
                Column('is_current', css_class='col-auto'),
            ),
            ButtonHolder(
                Submit('submit', 'Save Version', css_class='btn btn-accent mt-3')
            ),
        )


class ExistingProjectScreenshots(LayoutObject):
    """Renders the current project screenshots with checkboxes for removal."""

    template = 'dashboard/includes/project_screenshots_field.html'

    def render(self, form, context, **kwargs):
        screenshots = form.instance.images.all() if form.instance.pk else []
        return render_to_string(self.template, {
            'screenshots': screenshots,
            'max_screenshots': MAX_PROJECT_IMAGES,
        })


class ExistingDesktopScreenshots(LayoutObject):
    """Renders existing desktop app screenshots with checkboxes for removal."""

    template = 'dashboard/includes/project_screenshots_field.html'

    def render(self, form, context, **kwargs):
        screenshots = form.instance.screenshots.all() if form.instance.pk else []
        return render_to_string(self.template, {
            'screenshots': screenshots,
            'max_screenshots': MAX_SCREENSHOTS,
        })


class ProjectForm(forms.ModelForm):
    screenshots = MultipleScreenshotField(
        required=False,
        label='Upload screenshots',
        widget=MultipleFileInput(attrs={
            'class': 'form-control',
            'accept': 'image/*',
        }),
        help_text=f'Select one or more images. A web app can have at most {MAX_PROJECT_IMAGES} screenshots in total.',
    )

    class Meta:
        model = WebProject
        fields = [
            'name', 'short_description', 'description', 'technologies',
            'image', 'live_demo_url', 'github_url', 'status', 'featured',
            'meta_title', 'meta_description', 'noindex',
        ]
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'short_description': forms.TextInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
            'technologies': forms.CheckboxSelectMultiple(),
            'live_demo_url': forms.URLInput(attrs={'class': 'form-control'}),
            'github_url': forms.URLInput(attrs={'class': 'form-control'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
            'image': forms.ClearableFileInput(attrs={'class': 'form-control'}),
            'featured': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'meta_title': forms.TextInput(attrs={'class': 'form-control'}),
            'meta_description': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_method = 'post'
        self.helper.form_enctype = 'multipart/form-data'
        self.helper.layout = Layout(
            'name',
            'short_description',
            'description',
            'technologies',
            Row(
                Column('image', css_class='col-md-6'),
                Column('status', css_class='col-md-6'),
            ),
            HTML('<hr class="my-4" style="border-color:var(--border-color);">'),
            HTML('<h6 class="fw-bold mb-3" style="color:var(--accent);"><i class="fas fa-images me-2"></i>Screenshots</h6>'),
            ExistingProjectScreenshots(),
            Field('screenshots'),
            HTML('<hr class="my-4" style="border-color:var(--border-color);">'),
            HTML('<h6 class="fw-bold mb-3" style="color:var(--accent);"><i class="fas fa-link me-2"></i>Links</h6>'),
            Row(
                Column('live_demo_url', css_class='col-md-6'),
                Column('github_url', css_class='col-md-6'),
            ),
            HTML('<hr class="my-4" style="border-color:var(--border-color);">'),
            HTML('<h6 class="fw-bold mb-3" style="color:var(--accent);"><i class="fas fa-cog me-2"></i>Settings</h6>'),
            Row(
                Column('featured', css_class='col-auto'),
            ),
            HTML('<hr class="my-4" style="border-color:var(--border-color);">'),
            HTML('<h6 class="fw-bold mb-3" style="color:var(--accent);"><i class="fas fa-search me-2"></i>SEO</h6>'),
            'meta_title',
            'meta_description',
            'noindex',
            ButtonHolder(
                Submit('submit', 'Save Project', css_class='btn btn-accent mt-3')
            ),
        )

    def get_screenshot_deletions(self):
        """Return the existing screenshots selected for deletion in this submission."""
        values = self.data.getlist('delete_screenshots') if hasattr(self.data, 'getlist') else []
        ids = []
        for value in values:
            try:
                ids.append(int(value))
            except (TypeError, ValueError):
                continue
        if not self.instance.pk or not ids:
            return ProjectImage.objects.none()
        return self.instance.images.filter(pk__in=ids)

    def clean_screenshots(self):
        files = self.files.getlist('screenshots') if hasattr(self.files, 'getlist') else []
        if len(files) > MAX_PROJECT_IMAGES:
            raise forms.ValidationError(
                f'Select at most {MAX_PROJECT_IMAGES} screenshots at a time.'
            )
        for uploaded in files:
            try:
                with Image.open(uploaded) as image:
                    image.verify()
            except Exception:
                raise forms.ValidationError('Each screenshot must be a valid image file.')
            uploaded.seek(0)
        return files

    def clean(self):
        cleaned_data = super().clean()
        if self.errors:
            return cleaned_data
        existing = self.instance.images.count() if self.instance.pk else 0
        remaining = existing - self.get_screenshot_deletions().count()
        new_files = len(cleaned_data.get('screenshots') or [])
        if remaining + new_files > MAX_PROJECT_IMAGES:
            self.add_error(
                'screenshots',
                f'A web app can have at most {MAX_PROJECT_IMAGES} screenshots. '
                'Remove existing screenshots or upload fewer new ones.',
            )
        return cleaned_data


class SkillForm(DisplayOrderMixin, forms.ModelForm):
    class Meta:
        model = Skill
        fields = ['name', 'category', 'category_type', 'proficiency_level', 'icon', 'display_order', 'is_featured']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'category': forms.Select(attrs={'class': 'form-select'}),
            'category_type': forms.Select(attrs={'class': 'form-select'}),
            'proficiency_level': forms.Select(attrs={'class': 'form-select'}),
            'icon': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. fab fa-python'}),
            'display_order': forms.NumberInput(attrs={'class': 'form-control'}),
            'is_featured': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }
        labels = {
            'is_featured': 'Featured skill',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_method = 'post'
        self.helper.layout = Layout(
            'name',
            Row(
                Column('category_type', css_class='col-md-6'),
                Column('category', css_class='col-md-6'),
            ),
            Row(
                Column('proficiency_level', css_class='col-md-6'),
                Column('display_order', css_class='col-md-6'),
            ),
            'icon',
            Row(
                Column('is_featured', css_class='col-auto'),
            ),
            ButtonHolder(
                Submit('submit', 'Save Skill', css_class='btn btn-accent mt-3')
            ),
        )


class BlogPostForm(forms.ModelForm):
    class Meta:
        model = BlogPost
        fields = [
            'title', 'category', 'subcategory', 'tags', 'featured_image', 'excerpt',
            'content', 'status', 'featured', 'is_recent', 'is_trending',
            'meta_title', 'meta_description', 'meta_keywords',
            'meta_og_title', 'meta_og_description', 'noindex',
        ]
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control'}),
            'excerpt': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
            'content': forms.Textarea(attrs={'class': 'form-control', 'rows': 8}),
            'category': forms.Select(attrs={'class': 'form-select'}),
            'subcategory': forms.Select(attrs={'class': 'form-select'}),
            'tags': forms.CheckboxSelectMultiple(),
            'status': forms.Select(attrs={'class': 'form-select'}),
            'featured_image': forms.ClearableFileInput(attrs={'class': 'form-control'}),
            'featured': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'is_recent': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'is_trending': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'meta_title': forms.TextInput(attrs={'class': 'form-control'}),
            'meta_description': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
            'meta_keywords': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
            'meta_og_title': forms.TextInput(attrs={'class': 'form-control'}),
            'meta_og_description': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
        }
        labels = {
            'featured': 'Featured post',
            'is_recent': 'Show in Recent Articles (sidebar)',
            'is_trending': 'Show in Trending / Must Read (sidebar)',
            'subcategory': 'Useful Website Sub-Category',
            'meta_keywords': 'Meta keywords',
            'meta_og_title': 'Meta OG title',
            'meta_og_description': 'Meta OG description',
        }
        help_texts = {
            'meta_title': 'Used for the page title tag and search engine results.',
            'meta_description': 'Used for the meta description tag.',
            'meta_keywords': 'Comma-separated keywords, e.g. AI, business, technology.',
            'meta_og_title': 'Used for the og:title tag when shared on social media. Falls back to the meta title.',
            'meta_og_description': 'Used for the og:description tag when shared on social media. Falls back to the meta description.',
            'subcategory': 'Only shown when the category is "Useful Websites". Select the sub-category this resource belongs to.',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['subcategory'].queryset = BlogSubCategory.objects.filter(is_active=True)
        self.fields['subcategory'].required = False
        self.fields['category'].required = True
        self.helper = FormHelper()
        self.helper.form_method = 'post'
        self.helper.form_enctype = 'multipart/form-data'
        self.helper.layout = Layout(
            'title',
            Row(
                Column(
                    'category',
                    HTML('''
                        <div class="mt-1 d-flex justify-content-end">
                            <button type="button" class="btn btn-sm btn-outline-accent" data-bs-toggle="modal" data-bs-target="#createCategoryModal" style="font-size:0.75rem;padding:2px 8px;">
                                <i class="fas fa-plus me-1"></i> New Category
                            </button>
                        </div>
                    '''),
                    css_class='col-md-6 mb-3'
                ),
                Column('status', css_class='col-md-6 mb-3'),
            ),
            Div(
                Field('subcategory', css_class='form-select'),
                css_class='mb-3',
                id='subcategoryFieldWrapper',
                style='display:none;'
            ),
            'tags',
            'featured_image',
            'excerpt',
            'content',
            HTML('<hr class="my-4" style="border-color:var(--border-color);">'),
            HTML('<h6 class="fw-bold mb-3" style="color:var(--accent);"><i class="fas fa-cog me-2"></i>Display Settings</h6>'),
            Row(
                Column('featured', css_class='col-md-4'),
                Column('is_recent', css_class='col-md-4'),
                Column('is_trending', css_class='col-md-4'),
            ),
            HTML('<hr class="my-4" style="border-color:var(--border-color);">'),
            HTML('<h6 class="fw-bold mb-3" style="color:var(--accent);"><i class="fas fa-search me-2"></i>SEO</h6>'),
            'meta_title',
            'meta_description',
            'meta_keywords',
            'meta_og_title',
            'meta_og_description',
            'noindex',
            ButtonHolder(
                Submit('submit', 'Save Post', css_class='btn btn-accent mt-3')
            ),
        )


class BlogCategoryForm(DisplayOrderMixin, forms.ModelForm):
    class Meta:
        model = BlogCategory
        fields = ['name', 'description', 'is_useful_websites_directory', 'display_order']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Artificial Intelligence, Tutorials'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Optional description of this category...'}),
            'is_useful_websites_directory': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'display_order': forms.NumberInput(attrs={'class': 'form-control'}),
        }
        labels = {
            'is_useful_websites_directory': 'Useful Websites Directory Category',
        }
        help_texts = {
            'is_useful_websites_directory': 'If enabled, sub-categories can be created under this category and shown in the Useful Websites directory.',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_method = 'post'
        self.helper.layout = Layout(
            'name',
            'description',
            Row(
                Column('is_useful_websites_directory', css_class='col-auto'),
                Column('display_order', css_class='col-md-3'),
            ),
            ButtonHolder(
                Submit('submit', 'Save Category', css_class='btn btn-accent mt-3')
            ),
        )


class BlogSubCategoryForm(DisplayOrderMixin, forms.ModelForm):
    class Meta:
        model = BlogSubCategory
        fields = ['name', 'category', 'image', 'display_order', 'is_active']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. React, Vue, Tailwind'}),
            'category': forms.Select(attrs={'class': 'form-select'}),
            'image': forms.ClearableFileInput(attrs={'class': 'form-control'}),
            'display_order': forms.NumberInput(attrs={'class': 'form-control'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['category'].queryset = BlogCategory.objects.all()
        self.helper = FormHelper()
        self.helper.form_method = 'post'
        self.helper.form_enctype = 'multipart/form-data'
        self.helper.layout = Layout(
            'name',
            'category',
            'image',
            Row(
                Column('display_order', css_class='col-md-6'),
                Column('is_active', css_class='col-md-6'),
            ),
            ButtonHolder(
                Submit('submit', 'Save Sub-Category', css_class='btn btn-accent mt-3')
            ),
        )


class TestimonialForm(DisplayOrderMixin, forms.ModelForm):
    class Meta:
        model = Testimonial
        fields = [
            'client_name', 'company', 'position', 'image', 'review',
            'rating', 'featured', 'is_active', 'display_order',
        ]
        widgets = {
            'client_name': forms.TextInput(attrs={'class': 'form-control'}),
            'company': forms.TextInput(attrs={'class': 'form-control'}),
            'position': forms.TextInput(attrs={'class': 'form-control'}),
            'review': forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
            'rating': forms.Select(attrs={'class': 'form-select'}),
            'display_order': forms.NumberInput(attrs={'class': 'form-control'}),
            'image': forms.ClearableFileInput(attrs={'class': 'form-control'}),
            'featured': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }
        labels = {
            'is_active': 'Active',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_method = 'post'
        self.helper.form_enctype = 'multipart/form-data'
        self.helper.layout = Layout(
            Row(
                Column('client_name', css_class='col-md-6'),
                Column('company', css_class='col-md-6'),
            ),
            'position',
            'review',
            Row(
                Column('rating', css_class='col-md-4'),
                Column('display_order', css_class='col-md-4'),
                Column('image', css_class='col-md-4'),
            ),
            Row(
                Column('featured', css_class='col-auto'),
                Column('is_active', css_class='col-auto'),
            ),
            ButtonHolder(
                Submit('submit', 'Save Testimonial', css_class='btn btn-accent mt-3')
            ),
        )


class CategoryForm(DisplayOrderMixin, forms.ModelForm):
    class Meta:
        model = ApplicationCategory
        fields = ['name', 'icon', 'description', 'display_order']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'icon': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. fas fa-code'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'display_order': forms.NumberInput(attrs={'class': 'form-control'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_method = 'post'
        self.helper.layout = Layout(
            'name',
            'icon',
            'description',
            'display_order',
            ButtonHolder(
                Submit('submit', 'Save Category', css_class='btn btn-accent mt-3')
            ),
        )


class SiteSettingsForm(forms.ModelForm):
    class Meta:
        model = SiteSettings
        fields = [
            'site_name', 'site_tagline', 'logo', 'favicon',
            'hero_title', 'hero_subtitle', 'hero_cta_text', 'hero_cta_url',
            'about_image', 'footer_text',
            'email', 'phone', 'address',
            'github_url', 'linkedin_url', 'twitter_url', 'youtube_url', 'facebook_url', 'instagram_url',
            'meta_title', 'meta_description', 'meta_keywords', 'og_image',
            'google_analytics_code',
        ]
        widgets = {
            'site_name': forms.TextInput(attrs={'class': 'form-control'}),
            'site_tagline': forms.TextInput(attrs={'class': 'form-control'}),
            'hero_title': forms.TextInput(attrs={'class': 'form-control'}),
            'hero_subtitle': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
            'hero_cta_text': forms.TextInput(attrs={'class': 'form-control'}),
            'hero_cta_url': forms.TextInput(attrs={'class': 'form-control'}),
            'footer_text': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'phone': forms.TextInput(attrs={'class': 'form-control'}),
            'address': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
            'github_url': forms.URLInput(attrs={'class': 'form-control', 'placeholder': 'https://github.com/username'}),
            'linkedin_url': forms.URLInput(attrs={'class': 'form-control', 'placeholder': 'https://www.linkedin.com/in/username'}),
            'twitter_url': forms.URLInput(attrs={'class': 'form-control', 'placeholder': 'https://x.com/username'}),
            'youtube_url': forms.URLInput(attrs={'class': 'form-control', 'placeholder': 'https://www.youtube.com/@channel'}),
            'facebook_url': forms.URLInput(attrs={'class': 'form-control', 'placeholder': 'https://www.facebook.com/username'}),
            'instagram_url': forms.URLInput(attrs={'class': 'form-control', 'placeholder': 'https://www.instagram.com/username'}),
            'meta_title': forms.TextInput(attrs={'class': 'form-control'}),
            'meta_description': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
            'meta_keywords': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
            'google_analytics_code': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Paste GA code here...'}),
            'logo': forms.ClearableFileInput(attrs={'class': 'form-control'}),
            'favicon': forms.ClearableFileInput(attrs={'class': 'form-control'}),
            'about_image': forms.ClearableFileInput(attrs={'class': 'form-control'}),
            'og_image': forms.ClearableFileInput(attrs={'class': 'form-control'}),
        }
        labels = {
            'github_url': 'GitHub URL',
            'linkedin_url': 'LinkedIn URL',
            'twitter_url': 'Twitter / X URL',
            'youtube_url': 'YouTube URL',
            'facebook_url': 'Facebook URL',
            'instagram_url': 'Instagram URL',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_method = 'post'
        self.helper.form_enctype = 'multipart/form-data'
        self.helper.layout = Layout(
            HTML('<h6 class="fw-bold mb-3" style="color:var(--accent);"><i class="fas fa-globe me-2"></i>General</h6>'),
            Row(
                Column('site_name', css_class='col-md-6'),
                Column('site_tagline', css_class='col-md-6'),
            ),
            Row(
                Column('logo', css_class='col-md-6'),
                Column('favicon', css_class='col-md-6'),
            ),
            HTML('<hr class="my-4" style="border-color:var(--border-color);">'),
            HTML('<h6 class="fw-bold mb-3" style="color:var(--accent);"><i class="fas fa-heading me-2"></i>Hero Section</h6>'),
            'hero_title',
            'hero_subtitle',
            Row(
                Column('hero_cta_text', css_class='col-md-6'),
                Column('hero_cta_url', css_class='col-md-6'),
            ),
            HTML('<hr class="my-4" style="border-color:var(--border-color);">'),
            HTML('<h6 class="fw-bold mb-3" style="color:var(--accent);"><i class="fas fa-image me-2"></i>About & Footer</h6>'),
            'about_image',
            'footer_text',
            HTML('<hr class="my-4" style="border-color:var(--border-color);">'),
            HTML('<h6 class="fw-bold mb-3" style="color:var(--accent);"><i class="fas fa-envelope me-2"></i>Contact Info</h6>'),
            Row(
                Column('email', css_class='col-md-6'),
                Column('phone', css_class='col-md-6'),
            ),
            'address',
            HTML('<hr class="my-4" style="border-color:var(--border-color);">'),
            HTML('<h6 class="fw-bold mb-3" style="color:var(--accent);"><i class="fas fa-share-alt me-2"></i>Social Links</h6>'),
            Row(
                Column('github_url', css_class='col-md-6'),
                Column('linkedin_url', css_class='col-md-6'),
            ),
            Row(
                Column('twitter_url', css_class='col-md-6'),
                Column('youtube_url', css_class='col-md-6'),
            ),
            Row(
                Column('facebook_url', css_class='col-md-6'),
                Column('instagram_url', css_class='col-md-6'),
            ),
            HTML('<hr class="my-4" style="border-color:var(--border-color);">'),
            HTML('<h6 class="fw-bold mb-3" style="color:var(--accent);"><i class="fas fa-search me-2"></i>SEO</h6>'),
            'meta_title',
            'meta_description',
            'meta_keywords',
            Row(
                Column('og_image', css_class='col-md-6'),
                Column('google_analytics_code', css_class='col-md-6'),
            ),
            ButtonHolder(
                Submit('submit', 'Save Settings', css_class='btn btn-accent mt-3')
            ),
        )


class MobileAppForm(DisplayOrderMixin, forms.ModelForm):
    class Meta:
        model = MobileApp
        fields = [
            'name', 'short_description', 'description', 'platform', 'technologies',
            'version', 'logo', 'image', 'play_store_url', 'app_store_url',
            'website_url', 'github_url', 'status', 'featured', 'display_order',
            'meta_title', 'meta_description', 'noindex',
        ]
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'short_description': forms.TextInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
            'platform': forms.Select(attrs={'class': 'form-select'}),
            'technologies': forms.CheckboxSelectMultiple(),
            'version': forms.TextInput(attrs={'class': 'form-control'}),
            'logo': forms.ClearableFileInput(attrs={'class': 'form-control'}),
            'image': forms.ClearableFileInput(attrs={'class': 'form-control'}),
            'play_store_url': forms.URLInput(attrs={'class': 'form-control'}),
            'app_store_url': forms.URLInput(attrs={'class': 'form-control'}),
            'website_url': forms.URLInput(attrs={'class': 'form-control'}),
            'github_url': forms.URLInput(attrs={'class': 'form-control'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
            'featured': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'display_order': forms.NumberInput(attrs={'class': 'form-control'}),
            'meta_title': forms.TextInput(attrs={'class': 'form-control'}),
            'meta_description': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_method = 'post'
        self.helper.form_enctype = 'multipart/form-data'
        self.helper.layout = Layout(
            Row(
                Column('name', css_class='col-md-8'),
                Column('version', css_class='col-md-4'),
            ),
            Row(
                Column('platform', css_class='col-md-6'),
                Column('status', css_class='col-md-6'),
            ),
            'short_description',
            'description',
            'technologies',
            HTML('<hr class="my-4" style="border-color:var(--border-color);">'),
            HTML('<h6 class="fw-bold mb-3" style="color:var(--accent);"><i class="fas fa-image me-2"></i>Media</h6>'),
            Row(
                Column('logo', css_class='col-md-6'),
                Column('image', css_class='col-md-6'),
            ),
            HTML('<hr class="my-4" style="border-color:var(--border-color);">'),
            HTML('<h6 class="fw-bold mb-3" style="color:var(--accent);"><i class="fas fa-link me-2"></i>Links</h6>'),
            Row(
                Column('play_store_url', css_class='col-md-6'),
                Column('app_store_url', css_class='col-md-6'),
            ),
            Row(
                Column('website_url', css_class='col-md-6'),
                Column('github_url', css_class='col-md-6'),
            ),
            HTML('<hr class="my-4" style="border-color:var(--border-color);">'),
            HTML('<h6 class="fw-bold mb-3" style="color:var(--accent);"><i class="fas fa-cog me-2"></i>Settings</h6>'),
            Row(
                Column('featured', css_class='col-auto'),
                Column('display_order', css_class='col-md-3'),
            ),
            HTML('<hr class="my-4" style="border-color:var(--border-color);">'),
            HTML('<h6 class="fw-bold mb-3" style="color:var(--accent);"><i class="fas fa-search me-2"></i>SEO</h6>'),
            'meta_title',
            'meta_description',
            'noindex',
            ButtonHolder(
                Submit('submit', 'Save Mobile App', css_class='btn btn-accent mt-3')
            ),
        )


class GraphicDesignForm(DisplayOrderMixin, forms.ModelForm):
    class Meta:
        model = GraphicDesignProject
        fields = [
            'name', 'category', 'short_description', 'description', 'image',
            'client', 'tools', 'project_url', 'featured', 'published',
            'display_order', 'meta_title', 'meta_description', 'noindex',
        ]
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'category': forms.Select(attrs={'class': 'form-select'}),
            'short_description': forms.TextInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
            'image': forms.ClearableFileInput(attrs={'class': 'form-control'}),
            'client': forms.TextInput(attrs={'class': 'form-control'}),
            'tools': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Photoshop, Illustrator, Figma'}),
            'project_url': forms.URLInput(attrs={'class': 'form-control'}),
            'featured': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'published': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'display_order': forms.NumberInput(attrs={'class': 'form-control'}),
            'meta_title': forms.TextInput(attrs={'class': 'form-control'}),
            'meta_description': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_method = 'post'
        self.helper.form_enctype = 'multipart/form-data'
        self.helper.layout = Layout(
            Row(
                Column('name', css_class='col-md-8'),
                Column('category', css_class='col-md-4'),
            ),
            'short_description',
            'description',
            HTML('<hr class="my-4" style="border-color:var(--border-color);">'),
            HTML('<h6 class="fw-bold mb-3" style="color:var(--accent);"><i class="fas fa-image me-2"></i>Media</h6>'),
            'image',
            HTML('<hr class="my-4" style="border-color:var(--border-color);">'),
            HTML('<h6 class="fw-bold mb-3" style="color:var(--accent);"><i class="fas fa-info-circle me-2"></i>Project Details</h6>'),
            Row(
                Column('client', css_class='col-md-6'),
                Column('tools', css_class='col-md-6'),
            ),
            'project_url',
            HTML('<hr class="my-4" style="border-color:var(--border-color);">'),
            HTML('<h6 class="fw-bold mb-3" style="color:var(--accent);"><i class="fas fa-cog me-2"></i>Settings</h6>'),
            Row(
                Column('featured', css_class='col-auto'),
                Column('published', css_class='col-auto'),
                Column('display_order', css_class='col-md-3'),
            ),
            HTML('<hr class="my-4" style="border-color:var(--border-color);">'),
            HTML('<h6 class="fw-bold mb-3" style="color:var(--accent);"><i class="fas fa-search me-2"></i>SEO</h6>'),
            'meta_title',
            'meta_description',
            'noindex',
            ButtonHolder(
                Submit('submit', 'Save Design Project', css_class='btn btn-accent mt-3')
            ),
        )
