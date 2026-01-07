"""
Standalone script to download and ingest a GTFS zip bundle into SQLite.

Example Usage:
python -m scripts.download_gtfs "https://storage.googleapis.com/datakaizenaibucket/gtfs/gtfs_delhi.zip" --output-db ./data/gtfs.sqlite
"""
import argparse
import asyncio
import tempfile
from pathlib import Path

import httpx

from app.transport.gtfs_loader import ingest_gtfs_zip


async def download_file(url: str, dest: Path) -> None:
    """Download a file asynchronously and save it."""
    async with httpx.AsyncClient(follow_redirects=True, timeout=120.0) as client:
        print(f"Downloading from {url}...")
        response = await client.get(url)
        response.raise_for_status()
        dest.write_bytes(response.content)
        print(f"Downloaded {len(response.content) / 1024 / 1024:.2f} MB to {dest}")


def main() -> None:
    """Entrypoint for the GTFS download and ingestion script."""
    parser = argparse.ArgumentParser(description="Download and ingest GTFS data.")
    parser.add_argument("url", type=str, help="URL of the GTFS zip file.")
    parser.add_argument(
        "--output-db",
        type=Path,
        default=Path("./data/gtfs.sqlite"),
        help="Path to the output SQLite database file.",
    )
    args = parser.parse_args()

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        zip_path = tmp_path / "gtfs.zip"

        asyncio.run(download_file(args.url, zip_path))

        print(f"Ingesting GTFS data into {args.output_db}...")
        ingest_gtfs_zip(zip_path, args.output_db)
        print("Ingestion complete.")


if __name__ == "__main__":
    main()
