from scraping.exceptions import ScraperNotFoundError
from scraping.scrapers.books_to_scrape import BooksToScrape


class ScraperRegistry:
    def __init__(self):
        self._scrapers = {}

    def register(self, scraper_class):
        if not scraper_class.scraper_key:
            raise ValueError('Scraper class must define scraper_key.')
        self._scrapers[scraper_class.scraper_key] = scraper_class
        return scraper_class

    def get(self, scraper_key):
        try:
            return self._scrapers[scraper_key]
        except KeyError as exc:
            raise ScraperNotFoundError(
                f'No scraper registered for key: {scraper_key}'
            ) from exc

    def create(self, scraper_key, **kwargs):
        scraper_class = self.get(scraper_key)
        return scraper_class(**kwargs)

    def keys(self):
        return sorted(self._scrapers.keys())


registry = ScraperRegistry()
registry.register(BooksToScrape)
