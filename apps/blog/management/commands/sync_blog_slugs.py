from django.core.management.base import BaseCommand
from django.utils.text import slugify

from apps.blog.models import BlogPost


class Command(BaseCommand):
    help = (
        "Sync BlogPost slugs to match current titles so sitemap URLs update automatically. "
        "Use --all to force-resync every post; otherwise only posts whose slug doesn't match the title are updated."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--all",
            action="store_true",
            help="Resync every post slug from its title (not just mismatched ones).",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Show what would change without saving.",
        )

    def handle(self, *args, **options):
        force_all = options["all"]
        dry_run = options["dry_run"]

        qs = BlogPost.objects.all().order_by("id")
        changed = 0
        checked = 0

        for post in qs.iterator():
            checked += 1
            auto = slugify(post.title) or "post"
            matches_title = post.slug == auto or post.slug.startswith(auto + "-")
            if matches_title and not force_all:
                continue

            old_slug = post.slug
            old_url = post.get_absolute_url()

            if dry_run:
                # Simulate the new slug without saving.
                base = auto
                candidate = base
                n = 1
                while BlogPost.objects.filter(slug=candidate).exclude(pk=post.pk).exists():
                    candidate = f"{base}-{n}"
                    n += 1
                new_slug = candidate
            else:
                post.save(sync_slug=True)
                post.refresh_from_db(fields=["slug"])
                new_slug = post.slug

            new_url = post.get_absolute_url() if not dry_run else old_url.replace(f"/{old_slug}/", f"/{new_slug}/")
            if old_slug != new_slug:
                changed += 1
                self.stdout.write(f"{post.pk}: {old_slug} -> {new_slug} | {old_url} -> {new_url}")

        mode = "DRY RUN" if dry_run else "APPLIED"
        self.stdout.write(self.style.SUCCESS(f"[{mode}] Checked {checked} posts; updated {changed} slug(s)."))
