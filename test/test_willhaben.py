import json

from src.willhaben import Deposit, WillhabenClient

CRITERIA = {'min_monthly_rent_eur': 800, 'max_monthly_rent_eur': 1500, 'min_area_sqm': 50}


def _ad(ad_id: str, **overrides: str) -> dict:
    attributes = {
        'HEADING': f'Wohnung {ad_id}',
        'SEO_URL': f'immobilien/d/mietwohnungen/wien/ad-{ad_id}/',
        'PRICE/AMOUNT': '1138.5',
        'ESTATE_SIZE/LIVING_AREA': '56',
        'NUMBER_OF_ROOMS': '2',
        'LOCATION': 'Wien, 04. Bezirk, Wieden',
        'POSTCODE': '1040',
        'PUBLISHED_String': '2026-12-26T16:34:49Z',
        'BODY_DYN': 'Beschreibung',
        'MMO': 'https://cache.willhaben.at/mmo/1_hoved.jpg',
    }
    attributes.update(overrides)
    return {
        'id': ad_id,
        'attributes': {'attribute': [
            {'name': name, 'values': [value]} for name, value in attributes.items() if value is not None
        ]},
    }


def _page(ads: list[dict]) -> str:
    data = {'props': {'pageProps': {'searchResult': {
        'rowsReturned': len(ads),
        'advertSummaryList': {'advertSummary': ads},
    }}}}
    return f'<html><script id="__NEXT_DATA__" type="application/json">{json.dumps(data)}</script></html>'


def test_parse_maps_attributes_to_listing():
    listing = WillhabenClient.parse(_page([_ad('1')]))[0]

    assert listing.title == 'Wohnung 1'
    assert str(listing.url) == 'https://www.willhaben.at/iad/immobilien/d/mietwohnungen/wien/ad-1/'
    assert listing.price_eur == 1138.5
    assert listing.area_sqm == 56
    assert listing.rooms == 2
    assert listing.district == 'Wien, 04. Bezirk, Wieden'
    assert listing.postcode == '1040'
    assert listing.published_at == '2026-12-26'
    assert [str(url) for url in listing.image_urls] == ['https://cache.willhaben.at/mmo/1_hoved.jpg']


def test_parse_skips_ads_without_required_fields():
    listings = WillhabenClient.parse(_page([_ad('1'), _ad('2', **{'NUMBER_OF_ROOMS': None})]))

    assert [listing.title for listing in listings] == ['Wohnung 1']


def test_search_pages_until_short_page_and_passes_criteria():
    requested = []
    pages = [_page([_ad('1'), _ad('2')]), _page([_ad('3')])]

    def fake_get(url: str) -> str:
        requested.append(url)
        return pages[len(requested) - 1]

    client = WillhabenClient(fetch_html=fake_get, rows_per_page=2, delay_seconds=0)
    listings = client.search(CRITERIA, max_pages=5)

    assert len(listings) == 3
    assert len(requested) == 2
    assert 'PRICE_FROM=800' in requested[0] and 'PRICE_TO=1500' in requested[0] and 'page=2' in requested[1]


def _first_url(criteria: dict) -> str:
    requested = []

    def fake_get(url: str) -> str:
        requested.append(url)
        return _page([])

    WillhabenClient(fetch_html=fake_get, delay_seconds=0).search(criteria, max_pages=1)
    return requested[0]


def test_search_sends_area_id_per_district():
    url = _first_url({**CRITERIA, 'districts': [2, 18]})

    assert 'areaId=117224' in url and 'areaId=117240' in url


def test_search_without_district_list_sends_no_area_id():
    assert 'areaId' not in _first_url({**CRITERIA, 'districts': 'all'})


def _detail_page(deposit: str | None, price_details: str = '<ul><li>Gesamtbelastung: 1090 Eur</li></ul>') -> str:
    attributes = [
        {'name': 'HEADING', 'values': ['Wohnung']},
        {'name': 'GENERAL_TEXT_ADVERT/Preis - Detailinformation', 'values': [price_details]},
    ]
    if deposit is not None:
        attributes.append({'name': 'ADDITIONAL_COST/DEPOSIT', 'values': [deposit]})
    data = {'props': {'pageProps': {'advertDetails': {'attributes': {'attribute': attributes}}}}}
    return f'<html><script id="__NEXT_DATA__" type="application/json">{json.dumps(data)}</script></html>'


def test_parse_deposit_reads_detail_page():
    assert WillhabenClient.parse_deposit(_detail_page('3800')) == Deposit(amount_eur=3800)
    assert WillhabenClient.parse_deposit(_detail_page(None)) == Deposit()


def test_parse_deposit_falls_back_to_price_details_text():
    html = _detail_page(None, '<ul><li>Gesamtbelastung: 1090 Eur</li><li>Kaution: 3 Bruttomonatsmieten\xa0</li></ul>')

    assert WillhabenClient.parse_deposit(html) == Deposit(note='3 Bruttomonatsmieten')


def test_add_deposits_fetches_only_unknown_listings_and_survives_errors():
    listings = WillhabenClient.parse(_page([_ad('1'), _ad('2'), _ad('3')]))
    known_url, new_url, broken_url = (str(listing.url) for listing in listings)
    requested = []

    def fake_get(url: str) -> str:
        requested.append(url)
        if url == broken_url:
            raise TimeoutError
        return _detail_page('2500')

    client = WillhabenClient(fetch_html=fake_get, delay_seconds=0)
    result = client.add_deposits(listings, known_deposits={known_url: Deposit(note='2 BMM')})

    assert [(listing.deposit_eur, listing.deposit_note) for listing in result] == [
        (None, '2 BMM'), (2500, None), (None, None)
    ]
    assert requested == [new_url, broken_url]


def test_parse_deposit_text_ignores_html_tags_and_mentions_without_colon():
    data = {'props': {'pageProps': {'advertDetails': {'attributes': {'attribute': [
        {'name': 'DESCRIPTION', 'values': ['<p>3 BMM Kaution, Vertragserrichtungsgebühr</p>']},
        {'name': 'BODY', 'values': ['<li><strong>Kaution:</strong> 3 BMM</li><li>Provision: 2</li>']},
    ]}}}}}
    html = f'<script id="__NEXT_DATA__" type="application/json">{json.dumps(data)}</script>'

    assert WillhabenClient.parse_deposit(html) == Deposit(note='3 BMM')


def test_parse_deposit_prefers_price_details_over_description():
    data = {'props': {'pageProps': {'advertDetails': {'attributes': {'attribute': [
        {'name': 'DESCRIPTION', 'values': ['<li><strong>Kaution:</strong> 3 BMM</li>']},
        {'name': 'GENERAL_TEXT_ADVERT/Preis - Detailinformation', 'values': ['<li>Kaution: 4.755,00\xa0EUR </li>']},
    ]}}}}}
    html = f'<script id="__NEXT_DATA__" type="application/json">{json.dumps(data)}</script>'

    assert WillhabenClient.parse_deposit(html) == Deposit(note='4.755,00 EUR')
