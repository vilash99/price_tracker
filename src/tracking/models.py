import hashlib
from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models

from common.models import TimeStampedModel


class PriceAvailability(models.TextChoices):
    IN_STOCK = 'in_stock', 'In Stock'
    OUT_OF_STOCK = 'out_of_stock', 'Out of Stock'
    UNKNOWN = 'unknown', 'Unknown'


class Competitor(TimeStampedModel):
    """
    Marketplace or competitor website that can be tracked.

    scraper_key maps this competitor to a scraper adapter later, without putting
    scraping logic in models.
    """

    name = models.CharField(max_length=150, unique=True)
    slug = models.SlugField(max_length=160, unique=True)
    base_url = models.URLField(max_length=500)
    scraper_key = models.SlugField(max_length=120, unique=True)
    default_currency = models.CharField(max_length=3, default='USD')
    is_active = models.BooleanField(default=True)
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ['name']
        indexes = [
            models.Index(fields=['slug']),
            models.Index(fields=['scraper_key']),
            models.Index(fields=['is_active']),
        ]

    def __str__(self):
        return self.name


class Product(TimeStampedModel):
    """
    Internal product owned by a user and tracked across one or more competitors.
    """

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='products',
    )
    name = models.CharField(max_length=255)
    sku = models.CharField(max_length=120, blank=True)
    brand = models.CharField(max_length=120, blank=True)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['name']
        constraints = [
            models.UniqueConstraint(
                fields=['owner', 'sku'],
                condition=~models.Q(sku=''),
                name='unique_product_sku_per_owner',
            ),
        ]
        indexes = [
            models.Index(fields=['owner', 'is_active']),
            models.Index(fields=['name']),
            models.Index(fields=['sku']),
        ]

    def __str__(self):
        return self.name


class TrackedItem(TimeStampedModel):
    """
    URL mapping between an internal product and a competitor listing.
    """

    class ScheduleType(models.TextChoices):
        GLOBAL = 'global', 'Use Global Schedule'
        MANUAL = 'manual', 'Manual Only'
        INTERVAL = 'interval', 'Custom Interval'

    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='tracked_items',
    )
    competitor = models.ForeignKey(
        Competitor,
        on_delete=models.PROTECT,
        related_name='tracked_items',
    )
    url = models.URLField(max_length=2048)
    url_hash = models.CharField(max_length=64, editable=False)
    external_id = models.CharField(max_length=255, blank=True)

    display_name = models.CharField(max_length=255, blank=True)
    currency = models.CharField(max_length=3, blank=True)
    is_active = models.BooleanField(default=True)
    current_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    previous_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    current_availability = models.CharField(
        max_length=20,
        choices=PriceAvailability.choices,
        default=PriceAvailability.UNKNOWN,
    )
    current_price_observed_at = models.DateTimeField(null=True, blank=True)

    schedule_type = models.CharField(
        max_length=20,
        choices=ScheduleType.choices,
        default=ScheduleType.GLOBAL,
    )
    scrape_interval_minutes = models.PositiveIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(5)],
    )
    last_scraped_at = models.DateTimeField(null=True, blank=True)
    next_scrape_at = models.DateTimeField(null=True, blank=True)

    alert_price_below = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    alert_price_increase_percent = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal('0.00'))],
    )

    class Meta:
        ordering = ['product__name', 'competitor__name']
        constraints = [
            models.UniqueConstraint(
                fields=['product', 'competitor', 'url_hash'],
                name='unique_tracked_url_per_product_competitor',
            ),
        ]
        indexes = [
            models.Index(fields=['product', 'is_active']),
            models.Index(fields=['competitor', 'is_active']),
            models.Index(fields=['is_active', 'next_scrape_at']),
            models.Index(fields=['url_hash']),
            models.Index(fields=['last_scraped_at']),
            models.Index(fields=['current_price']),
            models.Index(fields=['current_price_observed_at']),
        ]

    def save(self, *args, **kwargs):
        self.url_hash = hashlib.sha256(self.url.encode('utf-8')).hexdigest()
        if not self.currency:
            self.currency = self.competitor.default_currency
        super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.product} @ {self.competitor}'


class PriceHistory(TimeStampedModel):
    """
    Append-only historical price observation for a tracked URL.
    """

    tracked_item = models.ForeignKey(
        TrackedItem,
        on_delete=models.CASCADE,
        related_name='price_history',
    )
    price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    currency = models.CharField(max_length=3)
    availability = models.CharField(
        max_length=20,
        choices=PriceAvailability.choices,
        default=PriceAvailability.UNKNOWN,
    )
    observed_at = models.DateTimeField(db_index=True)
    source_payload = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ['-observed_at']
        indexes = [
            models.Index(fields=['tracked_item', '-observed_at']),
            models.Index(fields=['tracked_item', 'price']),
            models.Index(fields=['observed_at']),
        ]

    def __str__(self):
        return f'{self.tracked_item} - {self.price} {self.currency}'


class ScrapeLog(TimeStampedModel):
    """
    Execution log for manual and scheduled scrape attempts.
    """

    class Status(models.TextChoices):
        PENDING = 'pending', 'Pending'
        RUNNING = 'running', 'Running'
        SUCCESS = 'success', 'Success'
        FAILED = 'failed', 'Failed'
        SKIPPED = 'skipped', 'Skipped'

    class Trigger(models.TextChoices):
        MANUAL = 'manual', 'Manual'
        SCHEDULED = 'scheduled', 'Scheduled'
        SYSTEM = 'system', 'System'

    tracked_item = models.ForeignKey(
        TrackedItem,
        on_delete=models.CASCADE,
        related_name='scrape_logs',
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )
    trigger = models.CharField(
        max_length=20,
        choices=Trigger.choices,
        default=Trigger.SCHEDULED,
    )
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    duration_ms = models.PositiveIntegerField(null=True, blank=True)
    error_message = models.TextField(blank=True)
    metadata = models.JSONField(default=dict, blank=True)

    initiated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='initiated_scrape_logs',
    )

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['tracked_item', '-created_at']),
            models.Index(fields=['status', '-created_at']),
            models.Index(fields=['trigger', '-created_at']),
        ]

    def __str__(self):
        return f'{self.tracked_item} - {self.status}'


class PriceAlert(TimeStampedModel):
    """
    Stored alert generated from a price observation.
    """

    class AlertType(models.TextChoices):
        PRICE_BELOW_THRESHOLD = 'price_below_threshold', 'Price Below Threshold'
        PRICE_INCREASE = 'price_increase', 'Price Increase'

    class Status(models.TextChoices):
        OPEN = 'open', 'Open'
        ACKNOWLEDGED = 'acknowledged', 'Acknowledged'
        RESOLVED = 'resolved', 'Resolved'

    tracked_item = models.ForeignKey(
        TrackedItem,
        on_delete=models.CASCADE,
        related_name='price_alerts',
    )
    price_history = models.ForeignKey(
        PriceHistory,
        on_delete=models.CASCADE,
        related_name='alerts',
    )
    alert_type = models.CharField(max_length=40, choices=AlertType.choices)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.OPEN,
    )

    previous_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
    )
    current_price = models.DecimalField(max_digits=12, decimal_places=2)
    change_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
    )
    change_percent = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        null=True,
        blank=True,
    )
    threshold_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
    )
    threshold_percent = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        null=True,
        blank=True,
    )
    currency = models.CharField(max_length=3)
    message = models.TextField(blank=True)
    triggered_at = models.DateTimeField(db_index=True)
    metadata = models.JSONField(default=dict, blank=True)

    acknowledged_at = models.DateTimeField(null=True, blank=True)
    acknowledged_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='acknowledged_price_alerts',
    )

    class Meta:
        ordering = ['-triggered_at']
        constraints = [
            models.UniqueConstraint(
                fields=['price_history', 'alert_type'],
                name='unique_price_alert_per_observation',
            ),
        ]
        indexes = [
            models.Index(fields=['tracked_item', 'status']),
            models.Index(fields=['alert_type', 'status']),
            models.Index(fields=['triggered_at']),
            models.Index(fields=['price_history', 'alert_type']),
        ]

    def __str__(self):
        return f'{self.get_alert_type_display()} - {self.tracked_item}'
