from django.contrib import admin

from .models import (
    Competitor,
    PriceAlert,
    PriceHistory,
    Product,
    ScrapeLog,
    TrackedItem,
)


@admin.register(Competitor)
class CompetitorAdmin(admin.ModelAdmin):
    list_display = ('name', 'scraper_key', 'base_url', 'is_active', 'created_at')
    list_filter = ('is_active',)
    search_fields = ('name', 'slug', 'base_url', 'scraper_key')
    prepopulated_fields = {'slug': ('name',)}


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('name', 'owner', 'sku', 'brand', 'is_active', 'created_at')
    list_filter = ('is_active', 'brand')
    search_fields = ('name', 'sku', 'brand', 'owner__username')
    raw_id_fields = ('owner',)


@admin.register(TrackedItem)
class TrackedItemAdmin(admin.ModelAdmin):
    list_display = (
        'product',
        'competitor',
        'current_price',
        'current_availability',
        'is_active',
        'schedule_type',
        'last_scraped_at',
        'next_scrape_at',
    )
    list_filter = ('is_active', 'competitor', 'schedule_type')
    search_fields = ('product__name', 'competitor__name', 'url', 'external_id')
    raw_id_fields = ('product', 'competitor')
    readonly_fields = ('url_hash', 'created_at', 'updated_at')


@admin.register(PriceHistory)
class PriceHistoryAdmin(admin.ModelAdmin):
    list_display = ('tracked_item', 'price', 'currency', 'availability', 'observed_at')
    list_filter = ('availability', 'currency', 'observed_at')
    search_fields = ('tracked_item__product__name', 'tracked_item__competitor__name')
    raw_id_fields = ('tracked_item',)
    readonly_fields = ('created_at', 'updated_at')


@admin.register(ScrapeLog)
class ScrapeLogAdmin(admin.ModelAdmin):
    list_display = ('tracked_item', 'status', 'trigger', 'started_at', 'finished_at')
    list_filter = ('status', 'trigger', 'created_at')
    search_fields = ('tracked_item__product__name', 'tracked_item__competitor__name')
    raw_id_fields = ('tracked_item', 'initiated_by')
    readonly_fields = ('created_at', 'updated_at')


@admin.register(PriceAlert)
class PriceAlertAdmin(admin.ModelAdmin):
    list_display = (
        'tracked_item',
        'alert_type',
        'status',
        'current_price',
        'previous_price',
        'change_percent',
        'triggered_at',
    )
    list_filter = ('alert_type', 'status', 'triggered_at')
    search_fields = (
        'tracked_item__product__name',
        'tracked_item__competitor__name',
        'message',
    )
    raw_id_fields = ('tracked_item', 'price_history', 'acknowledged_by')
    readonly_fields = ('created_at', 'updated_at')
