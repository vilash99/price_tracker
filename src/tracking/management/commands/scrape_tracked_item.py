from django.core.management.base import BaseCommand, CommandError

from scraping.exceptions import ScrapingError
from tracking.models import ScrapeLog, TrackedItem
from tracking.services.scraping import TrackedItemScrapeService


class Command(BaseCommand):
    help = 'Scrape one tracked item immediately without Celery.'

    def add_arguments(self, parser):
        parser.add_argument('tracked_item_id', type=int)

    def handle(self, *args, **options):
        tracked_item_id = options['tracked_item_id']

        try:
            tracked_item = TrackedItem.objects.select_related(
                'product',
                'competitor',
            ).get(pk=tracked_item_id)
        except TrackedItem.DoesNotExist as exc:
            raise CommandError(
                f'TrackedItem with id={tracked_item_id} does not exist.'
            ) from exc

        self.stdout.write(
            f'Scraping {tracked_item.product} from '
            f'{tracked_item.competitor} using '
            f'"{tracked_item.competitor.scraper_key}"...'
        )

        try:
            outcome = TrackedItemScrapeService().scrape(
                tracked_item.pk,
                trigger=ScrapeLog.Trigger.MANUAL,
            )
        except ScrapingError as exc:
            raise CommandError(f'Scraping failed: {exc}') from exc

        if outcome.price_history is None:
            self.stdout.write(
                self.style.WARNING(
                    f'Scrape skipped. Log id={outcome.scrape_log.pk}, '
                    f'status={outcome.scrape_log.status}'
                )
            )
            return

        price_history = outcome.price_history
        self.stdout.write(self.style.SUCCESS('Scrape completed successfully.'))
        self.stdout.write(f'PriceHistory id: {price_history.pk}')
        self.stdout.write(
            f'Price: {price_history.price} {price_history.currency}'
        )
        self.stdout.write(f'Availability: {price_history.availability}')
        self.stdout.write(f'ScrapeLog id: {outcome.scrape_log.pk}')
