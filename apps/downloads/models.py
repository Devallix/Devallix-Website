from django.db import models
from django.conf import settings


class Download(models.Model):
    application = models.ForeignKey('desktop_apps.DesktopApplication', on_delete=models.CASCADE, related_name='downloads')
    version = models.ForeignKey('desktop_apps.ApplicationVersion', on_delete=models.SET_NULL, null=True, blank=True, related_name='downloads')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    ip_address = models.GenericIPAddressField(blank=True, null=True)
    user_agent = models.TextField(blank=True)
    # Approximate location resolved from ip_address at download time. These
    # stay blank when the IP is private or geolocation is unavailable.
    country = models.CharField(max_length=100, blank=True)
    country_code = models.CharField(max_length=2, blank=True)
    region = models.CharField(max_length=100, blank=True)
    city = models.CharField(max_length=100, blank=True)
    downloaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-downloaded_at']
        verbose_name = 'Download'
        verbose_name_plural = 'Downloads'
        indexes = [
            models.Index(fields=['-downloaded_at'], name='download_date_idx'),
            models.Index(fields=['application', '-downloaded_at'], name='download_app_date_idx'),
            models.Index(fields=['ip_address'], name='download_ip_idx'),
            models.Index(fields=['country_code'], name='download_country_idx'),
            models.Index(fields=['city'], name='download_city_idx'),
        ]

    def __str__(self):
        return f"Download: {self.application.name} by {self.user or self.ip_address}"

    @property
    def location_label(self):
        """Human-readable city/country label, or an empty string."""
        return ', '.join(part for part in (self.city, self.country) if part)
