import argparse
import json
import logging
import webbrowser
from pathlib import Path

import yaml

from src.filters import filter_listings
from src.image_embedder import ImageEmbedder
from src.models import Listing
from src.report import render_report
from src.willhaben import Deposit, WillhabenClient

IMAGE_CACHE_DIR = "data/image_cache"


def load_config(path: str) -> dict:
    with Path(path).open(encoding="utf-8") as file:
        return yaml.safe_load(file)


def load_listings(path: str) -> list[Listing]:
    with Path(path).open(encoding="utf-8") as file:
        raw = json.load(file)
    if not isinstance(raw, list):
        raise ValueError("Файл з оголошеннями має містити JSON-масив.")
    return [Listing.model_validate(item) for item in raw]


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Фільтр квартир у Відні та генератор HTML-звіту."
    )
    parser.add_argument("--config", default="config.yaml")
    parser.add_argument("--input", default="data/listings.json")
    parser.add_argument(
        "--fetch",
        action="store_true",
        help="Завантажити оголошення з Willhaben і перезаписати --input.",
    )
    args = parser.parse_args()

    config = load_config(args.config)
    if args.fetch:
        logging.basicConfig(level=logging.INFO, format="%(message)s")
        client = WillhabenClient()
        found = client.search(config["search"], config["search"].get("max_pages", 3))
        known_deposits = {
            str(item.url): Deposit(item.deposit_eur, item.deposit_note)
            for item in (load_listings(args.input) if Path(args.input).exists() else [])
        }
        # Only matching listings get a detail-page request for Kaution.
        fetched = client.add_deposits(filter_listings(found, config), known_deposits)
        Path(args.input).write_text(
            json.dumps(
                [item.model_dump(mode="json") for item in fetched],
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
    listings = load_listings(args.input)
    matched = filter_listings(listings, config)

    report = render_report(
        matched,
        config["report"]["title"],
        config["report"]["output"],
        ImageEmbedder(Path(IMAGE_CACHE_DIR)).to_data_uri
        if config["report"].get("embed_images", False)
        else str,
    )
    print(f"Знайдено оголошень у вхідному файлі: {len(listings)}")
    print(f"Відповідають критеріям: {len(matched)}")
    print(f"HTML-звіт: {report}")

    if config["report"].get("open_after_generation", True):
        webbrowser.open(report.as_uri())


if __name__ == "__main__":
    main()
