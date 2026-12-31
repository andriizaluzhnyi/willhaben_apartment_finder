# Willhaben Apartment Finder

Локальна Python CLI-програма для фільтрації оголошень оренди у Відні та створення HTML-звіту українською мовою.

## Критерії за замовчуванням

- Відень, усі райони
- Оренда до €1 500/місяць
- Площа від 50 м²
- Від 3 кімнат

Значення змінюються у `config.yaml`.

## Важливо про джерело оголошень

Поточні умови Willhaben забороняють копіювання оголошень автоматичними засобами (Robot/Crawler) без попереднього дозволу правовласників. Режим `--fetch` читає недокументований JSON (`__NEXT_DATA__`) зі сторінок пошуку willhaben.at: використовуй його лише для особистого пошуку, з невеликим `max_pages`, і на власний ризик. Формат сторінок може змінитися без попередження. CAPTCHA та захист від ботів програма не обходить.

Kaution є лише на сторінці оголошення, тому `--fetch` відкриває сторінку кожного нового оголошення, що відповідає критеріям (пауза 2 с). Перший запуск триває кілька хвилин; надалі вже відомі значення беруться з попереднього `data/listings.json`.

Без `--fetch` програма працює лише з `data/listings.json`, який можна заповнювати вручну.

Пошук на Willhaben:
https://www.willhaben.at/iad/immobilien/mietwohnungen

Willhaben також пропонує власний Suchagent, який повідомляє про нові оголошення; його можна налаштувати на сайті після встановлення потрібних фільтрів.

## Встановлення

Потрібні Python 3.13+ та [uv](https://docs.astral.sh/uv/).

```bash
uv sync
```

## Запуск

```bash
uv run python -m src.main            # звіт з data/listings.json
uv run python -m src.main --fetch    # спершу завантажити оголошення з Willhaben (перезаписує data/listings.json)
uv run pytest                        # тести
```

Програма читає `data/listings.json`, застосовує фільтри та створює `reports/vienna-apartments.html`. Звіт автоматично відкривається у браузері.

З `report.embed_images: true` фото вбудовуються у HTML (base64), тож файлом можна поділитися, і він працює без інтернету. Завантажені фото кешуються в `data/image_cache/`; папку можна видалити будь-коли.

## Формат вхідних даних

`data/listings.json` — JSON-масив об'єктів:

```json
[
  {
    "title": "3-Zimmer-Wohnung",
    "url": "https://www.willhaben.at/iad/immobilien/",
    "price_eur": 1450,
    "deposit_eur": 4350,
    "area_sqm": 72,
    "rooms": 3,
    "district": "Wien 10., Favoriten",
    "address": "Wien",
    "postcode": "1100",
    "published_at": "2026-12-26",
    "image_urls": ["https://example.com/photo.jpg"],
    "features": ["Balkon", "Lift"]
  }
]
```

`postcode` — поштовий індекс; з нього визначається район для фільтра `districts` (1100 → 10-й район). Якщо в `config.yaml` задано список районів, оголошення без індексу не потрапляють у звіт.

Райони задаються номерами: `districts: [2, 3, 4]` або `districts: all`.

`image_urls` — необов'язковий список URL зображень, які дозволено використовувати. Якщо фото немає, картка покаже заглушку.

## Структура

```text
willhaben-apartment-finder/
├── config.yaml
├── data/listings.json
├── src/
│   ├── filters.py
│   ├── main.py
│   ├── models.py
│   └── report.py
└── templates/report.html
```
