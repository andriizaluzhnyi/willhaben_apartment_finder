from src.models import Listing
from src.report import render_report


def test_report_exposes_sort_keys_and_sort_control(tmp_path):
    listing = Listing(title='A', url='https://www.willhaben.at/', price_eur=1000, area_sqm=50, rooms=3, published_at='2026-12-24')

    html = render_report([listing], 'Title', str(tmp_path / 'report.html')).read_text(encoding='utf-8')

    assert 'data-price="1000.0"' in html
    assert 'data-price-per-sqm="20.0"' in html
    assert 'data-rooms="3.0"' in html
    assert 'data-published="2026-12-24"' in html
    assert 'value="published:-1"' in html
    assert 'id="sort"' in html


def test_report_uses_image_src_for_photos(tmp_path):
    listing = Listing(
        title='A', url='https://www.willhaben.at/', price_eur=1000, area_sqm=50, rooms=3,
        image_urls=['https://cache.willhaben.at/mmo/1_hoved.jpg'],
    )

    html = render_report(
        [listing], 'Title', str(tmp_path / 'report.html'), image_src=lambda url: 'data:image/jpeg;base64,AAAA'
    ).read_text(encoding='utf-8')

    assert 'src="data:image/jpeg;base64,AAAA"' in html
    assert 'cache.willhaben.at' not in html


def test_report_has_mark_buttons_and_mark_filters(tmp_path):
    listing = Listing(title='A', url='https://www.willhaben.at/iad/ad-1/', price_eur=1000, area_sqm=50, rooms=3)

    html = render_report([listing], 'Title', str(tmp_path / 'report.html')).read_text(encoding='utf-8')

    assert 'data-url="https://www.willhaben.at/iad/ad-1/"' in html
    for mark in ('viewed', 'like', 'dislike'):
        assert f'data-mark="{mark}"' in html
    for filter_id in ('only-viewed', 'only-liked', 'hide-viewed', 'hide-disliked'):
        assert f'id="{filter_id}"' in html


def test_report_shows_deposit_when_known(tmp_path):
    listing = Listing(title='A', url='https://www.willhaben.at/', price_eur=1000, area_sqm=50, rooms=3, deposit_eur=3800)

    html = render_report([listing], 'Title', str(tmp_path / 'report.html')).read_text(encoding='utf-8')

    assert 'Kaution: €3800' in html


def test_report_shows_deposit_note_when_amount_unknown(tmp_path):
    listing = Listing(
        title='A', url='https://www.willhaben.at/', price_eur=1000, area_sqm=50, rooms=3, deposit_note='3 BMM'
    )

    html = render_report([listing], 'Title', str(tmp_path / 'report.html')).read_text(encoding='utf-8')

    assert 'Kaution: 3 BMM' in html
