from django.db import models
from django.utils.text import slugify
from django.urls import reverse
from django.conf import settings

from apps.core.seo import is_thin_content


class BlogCategory(models.Model):
    name = models.CharField(max_length=100)
    slug = models.SlugField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    display_order = models.PositiveIntegerField(default=0)
    is_useful_websites_directory = models.BooleanField(default=False, help_text='If enabled, this category appears as the Useful Websites directory parent.')

    class Meta:
        ordering = ['display_order']
        verbose_name = 'Blog Category'
        verbose_name_plural = 'Blog Categories'

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.name) or 'category'
            slug = base_slug
            counter = 1
            while BlogCategory.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base_slug}-{counter}"
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse('blog:category_detail', kwargs={'slug': self.slug})


class BlogSubCategory(models.Model):
    name = models.CharField(max_length=100)
    slug = models.SlugField(max_length=100, unique=True)
    category = models.ForeignKey(BlogCategory, on_delete=models.CASCADE, related_name='subcategories')
    image = models.ImageField(upload_to='uploads/blog/subcategories/', blank=True, null=True)
    display_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['display_order', 'name']
        verbose_name = 'Blog Sub-Category'
        verbose_name_plural = 'Blog Sub-Categories'

    def __str__(self):
        return f"{self.category.name} / {self.name}"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name) or 'subcategory'
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse(
            'blog:useful_website_directory_subcategory', kwargs={'slug': self.slug}
        )


class Tag(models.Model):
    name = models.CharField(max_length=100)
    slug = models.SlugField(max_length=100, unique=True)

    class Meta:
        verbose_name = 'Tag'
        verbose_name_plural = 'Tags'

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse('blog:tag_detail', kwargs={'slug': self.slug})


class BlogPost(models.Model):
    STATUS_CHOICES = [
        ('draft', 'Draft'),
        ('published', 'Published'),
    ]

    title = models.CharField(max_length=300)
    slug = models.SlugField(max_length=300, unique=True)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='blog_posts')
    category = models.ForeignKey(BlogCategory, on_delete=models.SET_NULL, null=True, blank=True, related_name='posts')
    subcategory = models.ForeignKey(BlogSubCategory, on_delete=models.SET_NULL, null=True, blank=True, related_name='posts')
    tags = models.ManyToManyField(Tag, blank=True, related_name='posts')
    featured_image = models.ImageField(upload_to='uploads/blog/', blank=True, null=True)
    excerpt = models.TextField(max_length=500, blank=True)
    content = models.TextField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='draft')
    featured = models.BooleanField(default=False)
    is_recent = models.BooleanField(default=False, verbose_name='Show in Recent Articles')
    is_trending = models.BooleanField(default=False, verbose_name='Trending / Must Read')
    views_count = models.PositiveIntegerField(default=0)
    meta_title = models.CharField(max_length=200, blank=True)
    meta_description = models.TextField(blank=True)
    meta_keywords = models.TextField(blank=True)
    meta_og_title = models.CharField(max_length=200, blank=True)
    meta_og_description = models.TextField(blank=True)
    noindex = models.BooleanField(
        default=False,
        help_text='Add <meta name="robots" content="noindex, follow"> and omit this page from the sitemap.',
    )
    published_at = models.DateTimeField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-published_at', '-created_at']
        verbose_name = 'Blog Post'
        verbose_name_plural = 'Blog Posts'
        indexes = [
            models.Index(fields=['status', '-published_at'], name='blog_post_status_published_idx'),
            models.Index(fields=['status', 'featured', '-published_at'], name='blog_post_status_featured_idx'),
            models.Index(fields=['status', '-views_count'], name='blog_post_status_views_idx'),
            models.Index(fields=['status', 'is_recent'], name='blog_post_recent_idx'),
            models.Index(fields=['status', 'is_trending'], name='blog_post_trending_idx'),
        ]

    def __str__(self):
        return self.title

    def sync_slug_from_title(self):
        """Force the slug to match the current title (used for bulk resyncs)."""
        self.slug = slugify(self.title) or 'post'

    def _record_slug_redirect(self, old_slug):
        if not old_slug or old_slug == self.slug:
            return
        BlogPostSlugRedirect.objects.update_or_create(
            slug=old_slug,
            defaults={'post': self},
        )
        # If the new slug was previously an old URL for another post, remove that stale mapping.
        BlogPostSlugRedirect.objects.filter(slug=self.slug).exclude(post=self).delete()

    def save(self, *args, **kwargs):
        sync_slug = kwargs.pop('sync_slug', False)
        old_slug = None
        if self.pk:
            old = type(self).objects.filter(pk=self.pk).values('title', 'slug').first()
            if old:
                old_slug = old['slug']
                if sync_slug:
                    self.sync_slug_from_title()
                elif old['title'] != self.title and old['slug'] == self.slug:
                    old_auto_slug = slugify(old['title']) or 'post'
                    # Auto-update only when the existing slug was derived from the old title.
                    # This keeps the URL in sync for normal edits without clobbering custom slugs.
                    if old['slug'] == old_auto_slug or old['slug'].startswith(old_auto_slug + '-'):
                        self.slug = slugify(self.title) or 'post'
        if not self.slug:
            self.slug = slugify(self.title) or 'post'

        base_slug = self.slug
        counter = 1
        while (
            type(self).objects.filter(slug=self.slug).exclude(pk=self.pk).exists()
            or BlogPostSlugRedirect.objects.filter(slug=self.slug).exclude(post_id=self.pk).exists()
        ):
            self.slug = f"{base_slug}-{counter}"
            counter += 1
        super().save(*args, **kwargs)
        if old_slug and old_slug != self.slug:
            self._record_slug_redirect(old_slug)

    def get_absolute_url(self):
        if self.category:
            return reverse('blog:post_detail', kwargs={'category_slug': self.category.slug, 'slug': self.slug})
        return reverse('blog:post_detail_plain', kwargs={'slug': self.slug})

    @property
    def is_thin(self):
        """Useful Websites entries with under 200 unique words are thin."""
        if self.category_id and self.category.is_useful_websites_directory:
            return is_thin_content(self.content)
        return False

    @property
    def is_indexable(self):
        return not self.noindex and not self.is_thin

    @property
    def likes_count(self):
        return self.likes.count()

    @property
    def approved_comments_count(self):
        return self.comments.filter(is_approved=True).count()

    def is_liked_by(self, request):
        if not request:
            return False
        if request.user.is_authenticated:
            return self.likes.filter(user=request.user).exists()
        session_key = request.session.session_key
        if session_key:
            return self.likes.filter(session_key=session_key).exists()
        return False


class BlogPostSlugRedirect(models.Model):
    """Stores old blog post slugs so changed URLs 301-redirect to the current post."""

    post = models.ForeignKey(BlogPost, on_delete=models.CASCADE, related_name='slug_redirects')
    slug = models.SlugField(max_length=300, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Blog Post Slug Redirect'
        verbose_name_plural = 'Blog Post Slug Redirects'
        indexes = [
            models.Index(fields=['slug'], name='blog_slugredir_slug_idx'),
        ]

    def __str__(self):
        return f"{self.slug} -> {self.post.slug}"


class Comment(models.Model):
    post = models.ForeignKey(BlogPost, on_delete=models.CASCADE, related_name='comments')
    name = models.CharField(max_length=100)
    email = models.EmailField(blank=True, null=True)
    body = models.TextField()
    is_approved = models.BooleanField(
        default=False,
        help_text='Comments are held for moderation before being shown publicly.',
    )
    ip_address = models.GenericIPAddressField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Comment'
        verbose_name_plural = 'Comments'
        indexes = [
            models.Index(fields=['post', 'is_approved', '-created_at'], name='blog_comment_approved_idx'),
            models.Index(fields=['is_approved'], name='blog_comment_status_idx'),
        ]

    def __str__(self):
        return f"Comment by {self.name} on {self.post.title}"


class PostLike(models.Model):
    post = models.ForeignKey(BlogPost, on_delete=models.CASCADE, related_name='likes')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True, blank=True, related_name='blog_likes')
    session_key = models.CharField(max_length=40, blank=True, null=True, db_index=True)
    ip_address = models.GenericIPAddressField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Post Like'
        verbose_name_plural = 'Post Likes'
        indexes = [
            models.Index(fields=['session_key'], name='blog_like_session_idx'),
            models.Index(fields=['ip_address'], name='blog_like_ip_idx'),
        ]

    def __str__(self):
        user_str = self.user.username if self.user else f"Guest ({self.session_key[:8] if self.session_key else 'anonymous'})"
        return f"Like by {user_str} on {self.post.title}"

