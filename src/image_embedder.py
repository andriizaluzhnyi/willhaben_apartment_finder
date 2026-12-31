"""Inlines report images as base64 data URIs so the HTML file can be shared without internet access."""
import base64
import hashlib
import logging
import mimetypes
from collections.abc import Callable
from pathlib import Path

from src.willhaben import http_get_bytes

logger = logging.getLogger(__name__)

DEFAULT_MIME_TYPE = 'image/jpeg'


class ImageEmbedder:
    """Downloads each image once into ``cache_dir`` and reuses it on later runs."""

    def __init__(self, cache_dir: Path, fetch_bytes: Callable[[str], bytes] = http_get_bytes):
        self._cache_dir = Path(cache_dir)
        self._fetch_bytes = fetch_bytes

    def to_data_uri(self, url: str) -> str:
        """Returns the original URL when the download fails, so the report still renders."""
        try:
            content = self._load(url)
        except OSError as error:
            logger.warning('Image not embedded, keeping URL %s: %s', url, error)
            return url
        mime_type = mimetypes.guess_type(url)[0] or DEFAULT_MIME_TYPE
        return f'data:{mime_type};base64,{base64.b64encode(content).decode("ascii")}'

    def _load(self, url: str) -> bytes:
        cached = self._cache_dir / hashlib.sha256(url.encode()).hexdigest()
        if cached.exists():
            return cached.read_bytes()
        content = self._fetch_bytes(url)
        self._cache_dir.mkdir(parents=True, exist_ok=True)
        cached.write_bytes(content)
        return content
