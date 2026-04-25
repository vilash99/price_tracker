from scraping.registry import registry


class ScrapeRunner:
    """
    Small orchestration service for running the correct scraper adapter.

    This deliberately accepts primitive values so it can be used by views,
    management commands, or Celery later without importing tracking models here.
    """

    def __init__(self, scraper_registry=None):
        self.registry = scraper_registry or registry

    def run(self, scraper_key, url):
        scraper = self.registry.create(scraper_key)
        return scraper.scrape(url)
