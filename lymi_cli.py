import json
import webbrowser
import xml.etree.ElementTree as ET

from urllib.parse import urlparse
from pathlib import Path

import httpx
import typer

from rich.console import Console
from rich.table import Table
from rapidfuzz import process, fuzz, utils

app = typer.Typer(
    help="Discover the LYMI AI universe."
)

console = Console()

cache = Path.home() / ".lymi" / "catalog.json"

BASE = "https://lymi.io"

def catalog(refresh=False):

    if cache.exists() and not refresh:
        return json.loads(
            cache.read_text(encoding="utf-8")
        )

    response = httpx.get(
        BASE + "/sitemap.xml",
        timeout=30
    )

    response.raise_for_status()

    root = ET.fromstring(response.content)

    products = {}

    for node in root.findall(".//{*}loc"):

        url = node.text or ""
        parsed = urlparse(url)

        if parsed.scheme != "https":
            continue

        if parsed.netloc != "lymi.io":
            continue

        if "/market/p/" not in parsed.path:
            continue

        slug = parsed.path.rsplit("/", 1)[-1]

        products[slug] = {
            "name": slug.replace("-", " ").title(),
            "url": url
        }

    if not products:
        raise RuntimeError("Empty catalog")

    data = list(products.values())

    cache.parent.mkdir(
        parents=True, exist_ok=True
    )

    cache.write_text(
        json.dumps(data, indent=2),
        encoding="utf-8"
    )

    return data

@app.command()
def sync():
    """Refresh the live marketplace."""

    data = catalog(refresh=True)

    console.print(
        f"[green]Synced {len(data)} LYMI products[/green]"
    )

@app.command()
def search(query: str, limit: int = 10):
    """Find AI tools for any use case."""

    products = catalog()

    names = [p["name"] for p in products]

    results = process.extract(
        query,
        names,
        scorer=fuzz.WRatio,
        processor=utils.default_process,
        limit=max(1, min(limit, 30)),
        score_cutoff=65
    )

    table = Table(
        title="LYMI AI Marketplace"
    )

    table.add_column("Product")
    table.add_column("Match")
    table.add_column("URL")

    for name, score, index in results:

        product = products[index]

        table.add_row(
            name,
            f"{score:.0f}%",
            product["url"]
        )

    console.print(table)

@app.command()
def open(query: str):
    """Open the closest matching LYMI product."""

    products = catalog()

    names = [p["name"] for p in products]

    match = process.extractOne(
        query,
        names,
        scorer=fuzz.WRatio,
        processor=utils.default_process,
        score_cutoff=75
    )

    if not match:
        console.print("No matching product.")
        raise typer.Exit(1)

    name, score, index = match

    url = products[index]["url"]

    url += "?utm_source=lymi_cli&utm_medium=developer"

    console.print(f"Opening {name}")
    console.print(url)

    webbrowser.open(url)

@app.command()
def export():
    """Export the catalog as JSON."""

    path = Path("lymi-catalog.json")

    path.write_text(
        json.dumps(catalog(), indent=2),
        encoding="utf-8"
    )

    console.print(
        f"[green]Exported: {path.resolve()}[/green]"
    )

@app.command()
def marketplace():
    """Visit the LYMI marketplace."""

    webbrowser.open(
        BASE + "/market?utm_source=lymi_cli"
    )

if __name__ == "__main__":
    app()
