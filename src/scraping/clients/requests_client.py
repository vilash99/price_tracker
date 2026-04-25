import requests

from scraping.exceptions import FetchError


class RequestsClient:
    def __init__(self, timeout=20, headers=None):
        self.timeout = timeout
        self.headers = headers or {
            'User-Agent': (
                'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
                'AppleWebKit/537.36 (KHTML, like Gecko) '
                'Chrome/123.0 Safari/537.36'
            ),
            'Accept-Language': 'en-US,en;q=0.9',
        }

    def get(self, url):
        try:
            response = requests.get(url, headers=self.headers, timeout=self.timeout)
            response.raise_for_status()
        except requests.RequestException as exc:
            raise FetchError(str(exc)) from exc

        return response.text
