class ScrapingError(Exception):
    """Base exception for scraping failures."""


class ScraperNotFoundError(ScrapingError):
    """Raised when no scraper is registered for a competitor."""


class FetchError(ScrapingError):
    """Raised when fetching a page fails."""


class ParseError(ScrapingError):
    """Raised when required data cannot be parsed from a page."""
