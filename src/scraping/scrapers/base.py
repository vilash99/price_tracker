from abc import ABC, abstractmethod
from decimal import Decimal, InvalidOperation
import re

from bs4 import BeautifulSoup

from scraping.clients.requests_client import RequestsClient
from scraping.exceptions import ParseError
from scraping.results import ScrapeResult


class BaseScraper(ABC):
    """
    Base adapter for a competitor website.

    Subclasses only define parsing behavior. Fetching, validation, and result
    shape stay consistent for every competitor.
    """

    scraper_key = None
    currency = 'USD'

    def __init__(self, client=None):
        self.client = client or RequestsClient()

    def scrape(self, url):
        html = self.fetch(url)
        soup = self.make_soup(html)

        result = ScrapeResult(
            title=self.extract_title(soup),
            price=self.extract_price(soup),
            currency=self.extract_currency(soup),
            availability=self.extract_availability(soup),
            raw=self.extract_raw(soup),
        )
        self.validate_result(result)
        return result

    def fetch(self, url):
        return self.client.get(url)

    def make_soup(self, html):
        return BeautifulSoup(html, 'html.parser')

    @abstractmethod
    def extract_title(self, soup):
        raise NotImplementedError

    @abstractmethod
    def extract_price(self, soup):
        raise NotImplementedError

    @abstractmethod
    def extract_availability(self, soup):
        raise NotImplementedError

    def extract_currency(self, soup):
        return self.currency

    def extract_raw(self, soup):
        return {}

    def validate_result(self, result):
        if not result.title:
            raise ParseError('Product title could not be extracted.')
        if result.price is None:
            raise ParseError('Product price could not be extracted.')

    def text_for_selector(self, soup, selector):
        element = soup.select_one(selector)
        if not element:
            return ''
        return element.get_text(' ', strip=True)

    def decimal_from_text(self, value):
        if not value:
            return None

        normalized = re.sub(r'[^0-9.]', '', value)
        if not normalized:
            return None

        try:
            return Decimal(normalized)
        except InvalidOperation:
            return None
