from src.models import Listing


def filter_listings(listings: list[Listing], config: dict) -> list[Listing]:
    criteria = config["search"]
    districts = criteria.get("districts", "all")
    selected = [
        item for item in listings
        if criteria.get("min_monthly_rent_eur", 0) <= item.price_eur <= criteria["max_monthly_rent_eur"]
        and item.area_sqm >= criteria["min_area_sqm"]
        and item.rooms >= criteria["min_rooms"]
        and (districts == "all" or item.vienna_district in districts)
    ]
    return sorted(selected, key=lambda item: (item.price_eur, -item.area_sqm))
