from dataclasses import dataclass, field
from datetime import timedelta
from time import monotonic

from django.db import transaction
from django.utils import timezone

from audit.models import log_action
from scraping.exceptions import ScrapingError
from scraping.services.scrape_runner import ScrapeRunner
from tracking.models import PriceAvailability, PriceHistory, ScrapeLog, TrackedItem
from tracking.services.alerts import PriceAlertService


@dataclass(frozen=True)
class TrackedItemScrapeOutcome:
    tracked_item: TrackedItem
    scrape_log: ScrapeLog
    price_history: PriceHistory | None = None
    alerts: list = field(default_factory=list)


class TrackedItemScrapeService:
    """
    Coordinates scraping and persistence for a tracked item.

    Scraper adapters remain in the scraping app. This service owns the database
    effects: price history, current price snapshot, scrape logs, and audit logs.
    """

    def __init__(self, scrape_runner=None, alert_service=None):
        self.scrape_runner = scrape_runner or ScrapeRunner()
        self.alert_service = alert_service or PriceAlertService()

    def scrape(self, tracked_item_id, *, trigger=ScrapeLog.Trigger.MANUAL, user=None):
        tracked_item = self._get_tracked_item(tracked_item_id)

        if not tracked_item.is_active:
            scrape_log = ScrapeLog.objects.create(
                tracked_item=tracked_item,
                status=ScrapeLog.Status.SKIPPED,
                trigger=trigger,
                initiated_by=user if self._is_authenticated(user) else None,
                metadata={'reason': 'Tracked item is inactive.'},
            )
            return TrackedItemScrapeOutcome(
                tracked_item=tracked_item,
                scrape_log=scrape_log,
            )

        scrape_log = ScrapeLog.objects.create(
            tracked_item=tracked_item,
            status=ScrapeLog.Status.RUNNING,
            trigger=trigger,
            started_at=timezone.now(),
            initiated_by=user if self._is_authenticated(user) else None,
        )

        started = monotonic()

        try:
            result = self.scrape_runner.run(
                tracked_item.competitor.scraper_key,
                tracked_item.url,
            )
            return self._record_success(
                tracked_item=tracked_item,
                scrape_log=scrape_log,
                result=result,
                duration_ms=self._duration_ms(started),
                user=user,
            )
        except ScrapingError as exc:
            self._record_failure(scrape_log, exc, started, expected=True, user=user)
            raise
        except Exception as exc:
            self._record_failure(scrape_log, exc, started, expected=False, user=user)
            raise

    def _get_tracked_item(self, tracked_item_id):
        return (
            TrackedItem.objects
            .select_related('product', 'competitor')
            .get(pk=tracked_item_id)
        )

    @transaction.atomic
    def _record_success(self, *, tracked_item, scrape_log, result, duration_ms, user):
        observed_at = timezone.now()
        availability = self._normalize_availability(result.availability)
        previous_price = tracked_item.current_price

        price_history = PriceHistory.objects.create(
            tracked_item=tracked_item,
            price=result.price,
            currency=result.currency or tracked_item.currency,
            availability=availability,
            observed_at=observed_at,
            source_payload=result.raw,
        )

        tracked_item.previous_price = previous_price
        tracked_item.current_price = result.price
        tracked_item.currency = result.currency or tracked_item.currency
        tracked_item.current_availability = availability
        tracked_item.current_price_observed_at = observed_at
        tracked_item.last_scraped_at = observed_at
        tracked_item.next_scrape_at = self._next_scrape_at(
            tracked_item,
            base_time=observed_at,
        )
        if result.title and not tracked_item.display_name:
            tracked_item.display_name = result.title
        tracked_item.save(update_fields=[
            'previous_price',
            'current_price',
            'currency',
            'current_availability',
            'current_price_observed_at',
            'last_scraped_at',
            'next_scrape_at',
            'display_name',
            'updated_at',
        ])

        scrape_log.status = ScrapeLog.Status.SUCCESS
        scrape_log.finished_at = timezone.now()
        scrape_log.duration_ms = duration_ms
        scrape_log.metadata = {
            'scraper_key': tracked_item.competitor.scraper_key,
            'price': str(result.price),
            'currency': result.currency,
            'availability': availability,
            'title': result.title,
        }
        scrape_log.save(update_fields=[
            'status',
            'finished_at',
            'duration_ms',
            'metadata',
            'updated_at',
        ])

        alerts = self.alert_service.evaluate_price_history(
            price_history,
            previous_price=previous_price,
            user=user,
        )

        self._log_success_audit(user, tracked_item, price_history, previous_price)

        return TrackedItemScrapeOutcome(
            tracked_item=tracked_item,
            scrape_log=scrape_log,
            price_history=price_history,
            alerts=alerts,
        )

    @transaction.atomic
    def _record_failure(self, scrape_log, exc, started, *, expected, user):
        tracked_item = scrape_log.tracked_item
        tracked_item.last_scraped_at = timezone.now()
        tracked_item.next_scrape_at = self._next_scrape_at(
            tracked_item,
            base_time=tracked_item.last_scraped_at,
        )
        tracked_item.save(update_fields=[
            'last_scraped_at',
            'next_scrape_at',
            'updated_at',
        ])

        scrape_log.status = ScrapeLog.Status.FAILED
        scrape_log.finished_at = timezone.now()
        scrape_log.duration_ms = self._duration_ms(started)
        scrape_log.error_message = str(exc)
        scrape_log.metadata = {
            'error_type': exc.__class__.__name__,
            'expected_scraping_error': expected,
        }
        scrape_log.save(update_fields=[
            'status',
            'finished_at',
            'duration_ms',
            'error_message',
            'metadata',
            'updated_at',
        ])

        log_action(
            user,
            'other',
            scrape_log,
            extra={
                'event': 'scrape_failed',
                'tracked_item_id': scrape_log.tracked_item_id,
                'error_type': exc.__class__.__name__,
                'error_message': str(exc),
            },
        )

    def _log_success_audit(self, user, tracked_item, price_history, previous_price):
        log_action(
            user,
            'other',
            price_history,
            changes={
                'price': {
                    'old': previous_price,
                    'new': price_history.price,
                },
                'availability': {
                    'old': None,
                    'new': price_history.availability,
                },
            },
            extra={
                'event': 'price_scraped',
                'tracked_item_id': tracked_item.pk,
                'competitor_id': tracked_item.competitor_id,
                'product_id': tracked_item.product_id,
            },
        )

    def _normalize_availability(self, availability):
        valid_values = {choice.value for choice in PriceAvailability}
        if availability in valid_values:
            return availability
        return PriceAvailability.UNKNOWN

    def _duration_ms(self, started):
        return int((monotonic() - started) * 1000)

    def _is_authenticated(self, user):
        return bool(user and getattr(user, 'is_authenticated', False))

    def _next_scrape_at(self, tracked_item, *, base_time):
        if (
            tracked_item.schedule_type == TrackedItem.ScheduleType.INTERVAL
            and tracked_item.scrape_interval_minutes
        ):
            return base_time + timedelta(
                minutes=tracked_item.scrape_interval_minutes,
            )
        return tracked_item.next_scrape_at
