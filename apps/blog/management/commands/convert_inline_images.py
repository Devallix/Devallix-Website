from django.core.management.base import BaseCommand

from apps.blog.models import BlogPost
from apps.dashboard.views import replace_base64_images


class Command(BaseCommand):
    help = 'Convert data:image base64 inline images in blog post content to media files.'

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true', help='Show what would change without saving.')
        parser.add_argument('--limit', type=int, default=0, help='Limit number of posts processed (0 = all).')

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        limit = options['limit']
        qs = BlogPost.objects.all().order_by('id')
        if limit:
            qs = qs[:limit]

        total_posts = 0
        total_images = 0
        for post in qs:
            content = post.content or ''
            if 'data:image' not in content:
                continue
            new_content, count = replace_base64_images(content)
            if count <= 0:
                continue
            total_posts += 1
            total_images += count
            self.stdout.write(f"{'[dry-run] ' if dry_run else ''}{post.pk} {post.slug}: {count} image(s)")
            if not dry_run:
                post.content = new_content
                post.save(update_fields=['content', 'updated_at'])

        self.stdout.write(self.style.SUCCESS(
            f"{'[dry-run] ' if dry_run else ''}Converted {total_images} image(s) across {total_posts} post(s)."
        ))
