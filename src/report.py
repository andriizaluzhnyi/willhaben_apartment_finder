from collections.abc import Callable
from pathlib import Path
from jinja2 import Environment, FileSystemLoader, select_autoescape
from src.models import Listing


def render_report(
    listings: list[Listing],
    title: str,
    output: str,
    image_src: Callable[[str], str] = str,
) -> Path:
    template_dir = Path(__file__).resolve().parent.parent / "templates"
    env = Environment(
        loader=FileSystemLoader(template_dir),
        autoescape=select_autoescape(["html", "xml"]),
    )
    template = env.get_template("report.html")
    destination = Path(output)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        template.render(title=title, listings=listings, image_src=image_src),
        encoding="utf-8",
    )
    return destination.resolve()
