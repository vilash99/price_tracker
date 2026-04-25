from scraping.scrapers.base import BaseScraper


class SelectorScraper(BaseScraper):
    """
    Reusable scraper for simple static pages where CSS selectors are enough.
    """

    selectors = {
        'title': '',
        'price': '',
        'availability': '',
    }

    in_stock_keywords = ('in stock', 'available')
    out_of_stock_keywords = ('out of stock', 'unavailable', 'currently unavailable')

    def extract_title(self, soup):
        return self.text_for_selector(soup, self.selectors['title'])

    def extract_price(self, soup):
        price_text = self.text_for_selector(soup, self.selectors['price'])
        return self.decimal_from_text(price_text)

    def extract_availability(self, soup):
        text = self.text_for_selector(soup, self.selectors['availability']).lower()
        if any(keyword in text for keyword in self.out_of_stock_keywords):
            return 'out_of_stock'
        if any(keyword in text for keyword in self.in_stock_keywords):
            return 'in_stock'
        return 'unknown'

    def extract_raw(self, soup):
        return {
            'selectors': self.selectors,
        }
