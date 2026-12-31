from pydantic import BaseModel, Field, HttpUrl


class Listing(BaseModel):
    title: str
    url: HttpUrl
    price_eur: float = Field(ge=0)
    deposit_eur: float | None = Field(default=None, ge=0)
    deposit_note: str | None = None
    area_sqm: float = Field(gt=0)
    rooms: float = Field(ge=0)
    district: str | None = None
    address: str | None = None
    postcode: str | None = None
    published_at: str | None = None
    description: str | None = None
    image_urls: list[HttpUrl] = Field(default_factory=list)
    features: list[str] = Field(default_factory=list)

    @property
    def price_per_sqm(self) -> float:
        return self.price_eur / self.area_sqm

    @property
    def vienna_district(self) -> int | None:
        """Vienna postcodes encode the district: 1040 -> 4, 1230 -> 23."""
        if self.postcode and len(self.postcode) == 4 and self.postcode.startswith("1") and self.postcode.isdigit():
            return int(self.postcode[1:3])
        return None
