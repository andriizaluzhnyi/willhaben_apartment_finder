from src.filters import filter_listings
from src.models import Listing

CONFIG = {'search': {
    'min_monthly_rent_eur': 800,
    'max_monthly_rent_eur': 1500,
    'min_area_sqm': 50,
    'min_rooms': 2,
}}


def _listing(price: float = 1000, postcode: str | None = None) -> Listing:
    return Listing(
        title=f'{price}', url='https://www.willhaben.at/', price_eur=price, area_sqm=60, rooms=2, postcode=postcode
    )


def test_filter_keeps_prices_within_min_and_max_inclusive():
    listings = [_listing(price) for price in (799, 800, 1500, 1501)]

    assert [item.price_eur for item in filter_listings(listings, CONFIG)] == [800, 1500]


def test_filter_keeps_only_listed_vienna_districts_by_postcode():
    config = {'search': {**CONFIG['search'], 'districts': [2, 18]}}
    listings = [_listing(postcode=code) for code in ('1020', '1180', '1060', None)]

    assert [item.postcode for item in filter_listings(listings, config)] == ['1020', '1180']


def test_filter_with_all_districts_keeps_listings_without_postcode():
    config = {'search': {**CONFIG['search'], 'districts': 'all'}}

    assert len(filter_listings([_listing(postcode=None), _listing(postcode='1060')], config)) == 2
