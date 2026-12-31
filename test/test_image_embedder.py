import base64

from src.image_embedder import ImageEmbedder

URL = 'https://cache.willhaben.at/mmo/1_hoved.jpg'
IMAGE = b'\xff\xd8jpeg-bytes'


def test_to_data_uri_embeds_downloaded_image(tmp_path):
    embedder = ImageEmbedder(tmp_path, fetch_bytes=lambda url: IMAGE)

    assert embedder.to_data_uri(URL) == 'data:image/jpeg;base64,' + base64.b64encode(IMAGE).decode()


def test_to_data_uri_downloads_each_url_once_across_runs(tmp_path):
    calls = []

    def fetch(url: str) -> bytes:
        calls.append(url)
        return IMAGE

    first = ImageEmbedder(tmp_path, fetch_bytes=fetch).to_data_uri(URL)
    second = ImageEmbedder(tmp_path, fetch_bytes=fetch).to_data_uri(URL)

    assert first == second
    assert calls == [URL]


def test_to_data_uri_keeps_url_when_download_fails(tmp_path):
    def fail(url: str) -> bytes:
        raise TimeoutError

    assert ImageEmbedder(tmp_path, fetch_bytes=fail).to_data_uri(URL) == URL
