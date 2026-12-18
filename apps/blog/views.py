from django.conf import settings
from django.views.generic import ListView, DetailView, View
from django.shortcuts import get_object_or_404, redirect
from django.http import Http404, JsonResponse
from django.contrib import messages
from django.db.models import Count, Q
from django.urls import reverse
from django.utils.html import strip_tags
from .models import BlogPost, BlogCategory, Tag, Comment, PostLike, BlogSubCategory, BlogPostSlugRedirect
from .forms import CommentForm
from .captcha import get_captcha_question
from apps.core.models import SiteSettings
from apps.core.utils import breadcrumbs_json_ld, get_client_ip, json_ld


class BlogListView(ListView):
    model = BlogPost
    template_name = 'blog/post_list.html'
    context_object_name = 'posts'
    paginate_by = 9

    def get_queryset(self):
        qs = BlogPost.objects.filter(status='published')
        category = self.request.GET.get('category')
        tag = self.request.GET.get('tag')
        search = self.request.GET.get('q')

        if category:
            qs = qs.filter(category__slug=category)
        if tag:
            qs = qs.filter(tags__slug=tag)
        if search:
            qs = qs.filter(title__icontains=search) | qs.filter(content__icontains=search)

        return (
            qs.select_related('author', 'category')
            .prefetch_related('tags')
            .order_by('-published_at', '-created_at')
            .annotate(
                likes_count_annotation=Count('likes', distinct=True),
                approved_comments_count_annotation=Count(
                    'comments', filter=Q(comments__is_approved=True), distinct=True
                ),
            )
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['categories'] = BlogCategory.objects.annotate(
            posts_count=Count('posts', filter=Q(posts__status='published'))
        ).filter(posts_count__gt=0)
        context['tags'] = Tag.objects.all()
        context['search_query'] = self.request.GET.get('q', '')
        context['current_category'] = self.request.GET.get('category', '')
        context['current_tag'] = self.request.GET.get('tag', '')
        return context


class BlogPostDetailView(DetailView):
    model = BlogPost
    template_name = 'blog/post_detail.html'
    context_object_name = 'post'

    def get_queryset(self):
        return (
            BlogPost.objects.filter(status='published')
            .select_related('author', 'category')
            .prefetch_related('tags')
            .annotate(
                likes_count_annotation=Count('likes', distinct=True),
                comments_count_annotation=Count(
                    'comments', filter=Q(comments__is_approved=True), distinct=True
                ),
            )
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['comments'] = self.object.comments.filter(is_approved=True)
        context['comment_form'] = CommentForm(request=self.request)
        context['has_liked'] = self.object.is_liked_by(self.request)
        context['likes_count'] = self.object.likes_count_annotation
        context['comments_count'] = self.object.comments_count_annotation
        context['related_posts'] = BlogPost.objects.filter(
            status='published', category=self.object.category
        ).exclude(pk=self.object.pk).select_related('category')[:3]
        context['recent_articles'] = BlogPost.objects.filter(
            status='published', is_recent=True
        ).exclude(pk=self.object.pk).select_related('category').order_by('-published_at', '-created_at')[:5]
        context['trending_articles'] = BlogPost.objects.filter(
            status='published', is_trending=True
        ).exclude(pk=self.object.pk).select_related('category').order_by('-views_count', '-published_at', '-created_at')[:5]

        base_url = f"https://{settings.SITE_DOMAIN}"
        article_url = f"{base_url}{self.object.get_absolute_url()}"
        site = SiteSettings.load()
        description = strip_tags(str(
            self.object.meta_description
            or self.object.excerpt
            or self.object.content[:300]
        ))[:300]
        article = {
            '@type': 'BlogPosting',
            'headline': self.object.title[:110],
            'description': description,
            'url': article_url,
            'mainEntityOfPage': {'@type': 'WebPage', '@id': article_url},
            'dateModified': self.object.updated_at.isoformat(),
            'author': {
                '@type': 'Person',
                'name': self.object.author.get_full_name() or self.object.author.username,
                'url': f'{base_url}/about/',
            },
            'publisher': {
                '@type': 'Organization',
                'name': site.short_name,
                'url': f'{base_url}/',
            },
            'inLanguage': 'en',
        }
        if self.object.published_at:
            article['datePublished'] = self.object.published_at.isoformat()
        if self.object.featured_image:
            article['image'] = f"{base_url}{self.object.featured_image.url}"
        if self.object.category:
            article['articleSection'] = self.object.category.name
        tags = [tag.name for tag in self.object.tags.all()]
        if tags:
            article['keywords'] = ', '.join(tags)
        context['article_json_ld'] = json_ld({
            '@context': 'https://schema.org',
            '@graph': [article],
        })

        breadcrumb_items = [
            ('Home', f'{base_url}/'),
            ('Blog', f'{base_url}{reverse("blog:post_list")}'),
        ]
        if self.object.category:
            breadcrumb_items.append((
                self.object.category.name,
                f'{base_url}{self.object.category.get_absolute_url()}',
            ))
        breadcrumb_items.append((self.object.title, article_url))
        context['breadcrumbs_json_ld'] = breadcrumbs_json_ld(breadcrumb_items)
        return context

    def get(self, request, *args, **kwargs):
        slug = self.kwargs.get('slug')
        category_slug = self.kwargs.get('category_slug')
        qs = BlogPost.objects.filter(status='published')
        if category_slug:
            qs = qs.filter(category__slug=category_slug)
        if not qs.filter(slug=slug).exists():
            redir = BlogPostSlugRedirect.objects.select_related('post__category').filter(slug=slug).first()
            if redir and redir.post.status == 'published':
                return redirect(redir.post.get_absolute_url(), permanent=True)
            raise Http404("No BlogPost matches the given query.")
        return super().get(request, *args, **kwargs)

    def get_object(self, queryset=None):
        queryset = queryset or self.get_queryset()
        slug = self.kwargs.get('slug')
        category_slug = self.kwargs.get('category_slug')
        if category_slug:
            queryset = queryset.filter(category__slug=category_slug)
        obj = get_object_or_404(queryset, slug=slug)
        obj.views_count += 1
        obj.save(update_fields=['views_count'])
        return obj


def legacy_websites_category_redirect(request):
    """301 the old /blog/category/websites/ URL to the current directory."""
    return redirect('blog:useful_website_directory', permanent=True)


def legacy_ai_category_redirect(request):
    """Permanently redirect the misspelled Artificial Intelligence category."""
    return redirect(
        'blog:category_detail', slug='artificial-intelligence', permanent=True
    )


def legacy_ai_post_redirect(request, slug):
    """Permanently redirect old post URLs that used the misspelled slug."""
    return redirect(
        'blog:post_detail',
        category_slug='artificial-intelligence',
        slug=slug,
        permanent=True,
    )


class BlogPostCommentCreateView(View):
    def post(self, request, slug, category_slug=None):
        queryset = BlogPost.objects.filter(status='published')
        if category_slug:
            queryset = queryset.filter(category__slug=category_slug)
        post = get_object_or_404(queryset, slug=slug)
        form = CommentForm(request.POST, request=request)
        is_ajax = request.headers.get('x-requested-with') == 'XMLHttpRequest' or request.POST.get('is_ajax') == '1' or 'application/json' in request.headers.get('Accept', '')

        if form.is_valid():
            comment = form.save(commit=False)
            comment.post = post
            comment.ip_address = get_client_ip(request)
            # Never publish unmoderated user content: it is where spam links hide.
            comment.is_approved = False
            comment.save()

            if is_ajax:
                return JsonResponse({
                    'status': 'success',
                    'message': 'Thanks! Your comment has been submitted and is awaiting moderation.',
                    'comments_count': post.approved_comments_count,
                    'captcha_question': get_captcha_question(request),
                })

            messages.success(request, 'Thanks! Your comment has been submitted and is awaiting moderation.')
            return redirect(f"{post.get_absolute_url()}#comments-section")

        if is_ajax:
            error_list = []
            for field, errors in form.errors.items():
                for err in errors:
                    error_list.append(f"{field.capitalize()}: {err}" if field != '__all__' else err)
            return JsonResponse({
                'status': 'error',
                'errors': form.errors,
                'message': error_list[0] if error_list else 'Please correct the errors in the form.',
                'captcha_question': get_captcha_question(request),
            }, status=400)

        messages.error(request, 'There was a problem submitting your comment. Please check the fields.')
        return redirect(f"{post.get_absolute_url()}#comment-form")


class BlogPostLikeToggleView(View):
    def post(self, request, slug, category_slug=None):
        queryset = BlogPost.objects.filter(status='published')
        if category_slug:
            queryset = queryset.filter(category__slug=category_slug)
        post = get_object_or_404(queryset, slug=slug)
        is_ajax = request.headers.get('x-requested-with') == 'XMLHttpRequest' or request.POST.get('is_ajax') == '1' or 'application/json' in request.headers.get('Accept', '')

        if not request.session.session_key:
            request.session.save()
        session_key = request.session.session_key
        ip = get_client_ip(request)

        if request.user.is_authenticated:
            existing_like = PostLike.objects.filter(post=post, user=request.user).first()
        else:
            existing_like = PostLike.objects.filter(post=post, session_key=session_key).first()

        if existing_like:
            existing_like.delete()
            liked = False
            msg = 'You unliked this article.'
        else:
            PostLike.objects.create(
                post=post,
                user=request.user if request.user.is_authenticated else None,
                session_key=session_key,
                ip_address=ip
            )
            liked = True
            msg = 'Thank you for liking this article!'

        likes_count = post.likes_count

        if is_ajax:
            return JsonResponse({
                'status': 'success',
                'liked': liked,
                'likes_count': likes_count,
                'message': msg
            })

        messages.info(request, msg)
        return redirect(f"{post.get_absolute_url()}#like-section")


class BlogCategoryDetailView(ListView):
    model = BlogPost
    template_name = 'blog/category_detail.html'
    context_object_name = 'posts'
    paginate_by = 9

    def get_queryset(self):
        self.category = get_object_or_404(BlogCategory, slug=self.kwargs['slug'])
        return BlogPost.objects.filter(
            status='published', category=self.category
        ).select_related('author', 'category').prefetch_related('tags')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['category'] = self.category
        context['categories'] = BlogCategory.objects.annotate(
            posts_count=Count('posts', filter=Q(posts__status='published'))
        ).filter(posts_count__gt=0)
        base_url = f"https://{settings.SITE_DOMAIN}"
        context['breadcrumbs_json_ld'] = breadcrumbs_json_ld([
            ('Home', f'{base_url}/'),
            ('Blog', f'{base_url}{reverse("blog:post_list")}'),
            (self.category.name, f'{base_url}{self.category.get_absolute_url()}'),
        ])
        return context


class BlogTagDetailView(ListView):
    model = BlogPost
    template_name = 'blog/tag_detail.html'
    context_object_name = 'posts'
    paginate_by = 9

    def get_queryset(self):
        self.tag = get_object_or_404(Tag, slug=self.kwargs['slug'])
        return BlogPost.objects.filter(
            status='published', tags=self.tag
        ).select_related('author', 'category').prefetch_related('tags')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['tag'] = self.tag
        context['tags'] = Tag.objects.all()
        base_url = f"https://{settings.SITE_DOMAIN}"
        context['breadcrumbs_json_ld'] = breadcrumbs_json_ld([
            ('Home', f'{base_url}/'),
            ('Blog', f'{base_url}{reverse("blog:post_list")}'),
            (f'#{self.tag.name}', f'{base_url}{self.tag.get_absolute_url()}'),
        ])
        return context


class DirectoryView(ListView):
    """Useful Websites directory - shows sub-categories as image cards."""
    template_name = 'blog/useful-website-directory.html'
    context_object_name = 'subcategories'
    paginate_by = None

    def get_queryset(self):
        self.useful_category = BlogCategory.objects.filter(
            is_useful_websites_directory=True
        ).first()
        if not self.useful_category:
            return BlogSubCategory.objects.none()
        return BlogSubCategory.objects.filter(
            category=self.useful_category, is_active=True
        ).annotate(
            posts_count=Count('posts', filter=Q(posts__status='published'))
        ).filter(posts_count__gt=0).order_by('display_order', 'name')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['useful_category'] = self.useful_category
        context['search_query'] = self.request.GET.get('q', '')
        base_url = f"https://{settings.SITE_DOMAIN}"
        context['breadcrumbs_json_ld'] = breadcrumbs_json_ld([
            ('Home', f'{base_url}/'),
            ('Blog', f'{base_url}{reverse("blog:post_list")}'),
            ('Useful Websites', f'{base_url}{reverse("blog:useful_website_directory")}'),
        ])
        return context


class DirectorySubCategoryView(ListView):
    """Shows published blog posts under a specific sub-category."""
    model = BlogPost
    template_name = 'blog/useful-website-directory_subcategory.html'
    context_object_name = 'posts'
    paginate_by = 9

    def get_queryset(self):
        self.subcategory = get_object_or_404(
            BlogSubCategory, slug=self.kwargs['slug'], is_active=True
        )
        qs = BlogPost.objects.filter(
            status='published', subcategory=self.subcategory
        ).select_related('author', 'category').prefetch_related('tags')
        search = self.request.GET.get('q')
        if search:
            qs = qs.filter(title__icontains=search) | qs.filter(content__icontains=search)
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['subcategory'] = self.subcategory
        context['search_query'] = self.request.GET.get('q', '')
        base_url = f"https://{settings.SITE_DOMAIN}"
        context['breadcrumbs_json_ld'] = breadcrumbs_json_ld([
            ('Home', f'{base_url}/'),
            ('Blog', f'{base_url}{reverse("blog:post_list")}'),
            ('Useful Websites', f'{base_url}{reverse("blog:useful_website_directory")}'),
            (
                self.subcategory.name,
                f'{base_url}{self.subcategory.get_absolute_url()}',
            ),
        ])
        return context
