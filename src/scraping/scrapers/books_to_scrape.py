from scraping.scrapers.generic import SelectorScraper


class BooksToScrape(SelectorScraper):
    scraper_key = 'books-to-scrape'
    currency = 'GBP'

    selectors = {
        'title': 'div.product_main h1',
        'price': 'div.product_main p.price_color',
        'availability': 'div.product_main p.instock',
    }
