from celery import shared_task
from django.utils import timezone

from tracking.models import ScrapeLog, TrackedItem
from tracking.services.scraping import TrackedItemScrapeService


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def scrape_tracked_item(self, tracked_item_id, trigger=ScrapeLog.Trigger.SCHEDULED):
    """
    Scrape one tracked item asynchronously.

    Views can call this for manual trigger support:
        scrape_tracked_item.delay(tracked_item.pk, ScrapeLog.Trigger.MANUAL)
    """

    outcome = TrackedItemScrapeService().scrape(
        tracked_item_id,
        trigger=trigger,
        user=None,
    )

    return {
        'tracked_item_id': tracked_item_id,
        'scrape_log_id': outcome.scrape_log.pk,
        'price_history_id': outcome.price_history.pk if outcome.price_history else None,
        'alert_ids': [alert.pk for alert in outcome.alerts],
        'status': outcome.scrape_log.status,
    }


@shared_task
def scrape_due_tracked_items():
    """
    Enqueue tracked items whose custom schedule is due.

    Celery Beat calls this periodically. Each URL is sent as its own task so
    many URLs can be processed concurrently by multiple workers later.
    """

    now = timezone.now()
    tracked_item_ids = list(
        TrackedItem.objects.filter(
            is_active=True,
            next_scrape_at__lte=now,
        ).values_list('id', flat=True)
    )

    for tracked_item_id in tracked_item_ids:
        scrape_tracked_item.delay(
            tracked_item_id,
            ScrapeLog.Trigger.SCHEDULED,
        )

    return {
        'queued': len(tracked_item_ids),
        'tracked_item_ids': tracked_item_ids,
    }


@shared_task
def scrape_all_active_tracked_items():
    """
    Utility task for global/manual bulk scraping.
    """

    tracked_item_ids = list(
        TrackedItem.objects.filter(is_active=True).values_list('id', flat=True)
    )

    for tracked_item_id in tracked_item_ids:
        scrape_tracked_item.delay(
            tracked_item_id,
            ScrapeLog.Trigger.SCHEDULED,
        )

    return {
        'queued': len(tracked_item_ids),
        'tracked_item_ids': tracked_item_ids,
    }
