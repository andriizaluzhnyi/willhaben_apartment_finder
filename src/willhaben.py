"""Fetches Vienna rental listings from the JSON embedded in Willhaben search pages.

Relies on the undocumented ``__NEXT_DATA__`` payload of willhaben.at, which may change
without notice. Willhaben terms forbid automated copying without permission: intended
for low-volume personal use only.
"""
import json
import logging
import re
import time
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from urllib.parse import urlencode

from pydantic import ValidationError

from src.models import Listing

logger = logging.getLogger(__name__)

SEARCH_URL = 'https://www.willhaben.at/iad/immobilien/mietwohnungen/wien'
AD_BASE_URL = 'https://www.willhaben.at/iad/'
USER_AGENT = 'willhaben-apartment-finder/0.1 (personal use)'
VIENNA_AREA_ID_OFFSET = 117222  # Willhaben areaId of Vienna district N is 117222 + N
DEPOSIT_TEXT_PATTERN = re.compile(r'Kaution\s*:\s*([^\n]{1,80})')
HTML_TAG_PATTERN = re.compile(r'<[^>]+>')
PRICE_DETAILS_PREFIX = 'GENERAL_TEXT_ADVERT'
NEXT_DATA_PATTERN = re.compile(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', re.S)


@dataclass(frozen=True)
class Deposit:
    """Kaution as a number when Willhaben provides one, otherwise the advertiser's text (e.g. '3 Bruttomonatsmieten')."""

    amount_eur: float | None = None
    note: str | None = None

    @property
    def is_known(self) -> bool:
        return self.amount_eur is not None or self.note is not None


def http_get_bytes(url: str) -> bytes:
    request = urllib.request.Request(url, headers={'User-Agent': USER_AGENT})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read()


def http_get(url: str) -> str:
    return http_get_bytes(url).decode('utf-8')


class WillhabenClient:
    """Pages through Willhaben search results; price, area and districts are filtered server-side."""

    def __init__(
        self,
        fetch_html: Callable[[str], str] = http_get,
        rows_per_page: int = 90,
        delay_seconds: float = 2.0,
    ):
        self._fetch_html = fetch_html
        self._rows_per_page = rows_per_page
        self._delay_seconds = delay_seconds

    def search(self, criteria: dict, max_pages: int) -> list[Listing]:
        listings: list[Listing] = []
        for page in range(1, max_pages + 1):
            if page > 1:
                time.sleep(self._delay_seconds)
            page_listings, rows_returned = self._parse_page(self._fetch_html(self._build_url(criteria, page)))
            listings.extend(page_listings)
            if rows_returned < self._rows_per_page:
                break
        return listings

    @classmethod
    def parse(cls, html: str) -> list[Listing]:
        return cls._parse_page(html)[0]

    def add_deposits(self, listings: list[Listing], known_deposits: dict[str, Deposit]) -> list[Listing]:
        """Opens the detail page only for listings missing from ``known_deposits``.

        A failed or deposit-less detail page leaves ``deposit_eur`` empty, so it is retried on the next fetch.
        """
        result = []
        for index, listing in enumerate(listings, start=1):
            url = str(listing.url)
            deposit = known_deposits.get(url, Deposit())
            if not deposit.is_known:
                time.sleep(self._delay_seconds)
                deposit = self._fetch_deposit(url)
                logger.info('Kaution %d/%d: %s', index, len(listings), deposit)
            result.append(listing.model_copy(update={'deposit_eur': deposit.amount_eur, 'deposit_note': deposit.note}))
        return result

    @classmethod
    def parse_deposit(cls, html: str) -> Deposit:
        """Prefers the structured ADDITIONAL_COST/DEPOSIT field, then 'Kaution: ...' in any attribute text."""
        attributes = cls._next_data(html)['advertDetails']['attributes']['attribute']
        amount = next((item['values'][0] for item in attributes if item['name'] == 'ADDITIONAL_COST/DEPOSIT' and item['values']), None)
        try:
            if amount is not None:
                return Deposit(amount_eur=float(amount))
        except ValueError:
            pass
        # Price-details block first: it is cleaner than the free-form description.
        for item in sorted(attributes, key=lambda item: not item['name'].startswith(PRICE_DETAILS_PREFIX)):
            text = HTML_TAG_PATTERN.sub('\n', ' '.join(item['values'])).replace('\xa0', ' ')
            match = DEPOSIT_TEXT_PATTERN.search(text)
            if match and (note := match.group(1).strip()):
                return Deposit(note=note)
        return Deposit()

    def _fetch_deposit(self, url: str) -> Deposit:
        try:
            return self.parse_deposit(self._fetch_html(url))
        except OSError as error:
            logger.warning('Kaution not loaded for %s: %s', url, error)
            return Deposit()

    def _build_url(self, criteria: dict, page: int) -> str:
        query = [
            ('PRICE_FROM', criteria.get('min_monthly_rent_eur', 0)),
            ('PRICE_TO', criteria['max_monthly_rent_eur']),
            ('ESTATE_SIZE/LIVING_AREA_FROM', criteria['min_area_sqm']),
            ('rows', self._rows_per_page),
            ('page', page),
        ]
        districts = criteria.get('districts', 'all')
        if districts != 'all':
            query += [('areaId', VIENNA_AREA_ID_OFFSET + district) for district in districts]
        return f'{SEARCH_URL}?{urlencode(query)}'

    @staticmethod
    def _next_data(html: str) -> dict:
        match = NEXT_DATA_PATTERN.search(html)
        if not match:
            raise ValueError('Willhaben page has no __NEXT_DATA__ payload; the page format may have changed.')
        return json.loads(match.group(1))['props']['pageProps']

    @classmethod
    def _parse_page(cls, html: str) -> tuple[list[Listing], int]:
        result = cls._next_data(html)['searchResult']
        ads = result['advertSummaryList']['advertSummary']
        listings = [listing for ad in ads if (listing := cls._to_listing(ad))]
        return listings, result['rowsReturned']

    @staticmethod
    def _to_listing(ad: dict) -> Listing | None:
        attrs = {item['name']: item['values'][0] for item in ad['attributes']['attribute'] if item['values']}
        try:
            return Listing(
                title=attrs.get('HEADING'),
                url=AD_BASE_URL + attrs.get('SEO_URL', ''),
                price_eur=attrs.get('PRICE/AMOUNT'),
                area_sqm=attrs.get('ESTATE_SIZE/LIVING_AREA') or attrs.get('ESTATE_SIZE'),
                rooms=attrs.get('NUMBER_OF_ROOMS'),
                district=attrs.get('LOCATION'),
                postcode=attrs.get('POSTCODE'),
                published_at=attrs.get('PUBLISHED_String', '')[:10] or None,
                description=attrs.get('BODY_DYN'),
                image_urls=[attrs['MMO']] if 'MMO' in attrs else [],
            )
        except ValidationError:
            logger.info('Skipping ad %s: missing or invalid fields', ad.get('id'))
            return None
