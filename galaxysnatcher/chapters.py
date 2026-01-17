from __future__ import annotations
from dataclasses import dataclass

import json
import logging
import platform
import re
from pathlib import Path
from urllib.parse import urlparse, quote
import requests
from bs4 import BeautifulSoup

from .download import download_all_chapters


@dataclass
class BookInfo:
    """Represents book metadata."""

    author: str
    title: str
    directory: Path


def parse_book_url(book_url: str) -> str:
    """Extract slug from book URL."""
    o = urlparse(book_url)
    slug = Path(o.path).name
    if not slug or slug == "/":
        # Try to get the slug from the full path
        path_parts = [p for p in o.path.split("/") if p]
        slug = path_parts[-1] if path_parts else ""

    if not slug:
        print("❌ Could not extract slug from the provided URL.")
        return ""
    return slug


def fetch_page_html(book_url: str) -> str | None:
    """Fetch the HTML page for the audiobook."""
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
        }
        response = requests.get(book_url, headers=headers, timeout=30)
        response.raise_for_status()
        return response.text
    except Exception as e:
        logging.error(f"Error fetching page HTML: {e}")
        return None


def extract_tracks_from_html(html: str) -> list[dict] | None:
    """Extract the tracks array from the JavaScript code in the HTML."""
    try:
        # Find the tracks array in the JavaScript code
        # Pattern: tracks = [ ... ],
        pattern = r"tracks\s*=\s*(\[[\s\S]*?\])\s*,"

        match = re.search(pattern, html)
        if not match:
            logging.error("Could not find tracks array in the HTML")
            return None

        tracks_json = match.group(1)

        # Parse the JSON array
        tracks = json.loads(tracks_json)

        # Filter out the welcome track (track 1)
        actual_tracks = [t for t in tracks if t.get("track", 0) > 1]

        logging.info(f"Found {len(actual_tracks)} chapters")
        return actual_tracks

    except json.JSONDecodeError as e:
        logging.error(f"Error parsing tracks JSON: {e}")
        return None
    except Exception as e:
        logging.error(f"Error extracting tracks: {e}")
        return None


def extract_book_metadata_from_html(html: str, slug: str) -> tuple[str, str]:
    """Extract author and book title from HTML."""
    try:
        soup = BeautifulSoup(html, "html.parser")

        # Try to extract title from various places
        book_title = None

        # Try meta tags
        og_title = soup.find("meta", property="og:title")
        if og_title and og_title.get("content"):
            book_title = og_title["content"]

        # Try <title> tag
        if not book_title:
            title_tag = soup.find("title")
            if title_tag:
                book_title = title_tag.get_text(strip=True)
                # Remove common suffixes like " - GalaxyAudiobook"
                book_title = re.sub(
                    r"\s*[-–—]\s*Galaxy.*$", "", book_title, flags=re.IGNORECASE
                )

        # Try h1 tag
        if not book_title:
            h1_tag = soup.find("h1")
            if h1_tag:
                book_title = h1_tag.get_text(strip=True)

        # Fallback to slug
        if not book_title:
            book_title = slug.replace("-", " ").title()

        # Try to find author (this might not always be available)
        author = "Unknown Author"

        # Look for author in various common patterns
        author_patterns = [
            soup.find("span", class_=re.compile(r"author", re.I)),
            soup.find("a", class_=re.compile(r"author", re.I)),
            soup.find("div", class_=re.compile(r"author", re.I)),
        ]

        for elem in author_patterns:
            if elem:
                author_text = elem.get_text(strip=True)
                if author_text:
                    author = author_text
                    break

        logging.info(f"Metadata found - Author: '{author}', Book Title: '{book_title}'")

        # Clean and sanitize folder names
        author = re.sub(r'[<>:"/\\|?*]', "", author).strip()
        book_title = re.sub(r'[<>:"/\\|?*]', "", book_title).strip()

        return author, book_title

    except Exception as e:
        logging.error(f"Error extracting metadata from HTML: {e}")
        # Fallback to slug-based title
        book_title = slug.replace("-", " ").title()
        book_title = re.sub(r'[<>:"/\\|?*]', "", book_title).strip()
        return "Unknown Author", book_title


def get_default_music_directory() -> Path:
    """Get platform-specific default Music directory for audiobooks.

    Returns:
        Path: Default directory for audiobooks
    """
    system = platform.system().lower()

    if system == "windows":
        # Windows: C:\Users\<Username>\Music
        music_dir = Path.home() / "Music"
    elif system == "darwin":
        # macOS: /Users/<Username>/Music
        music_dir = Path.home() / "Music"
    elif system == "linux":
        # Linux: /home/<Username>/Music
        music_dir = Path.home() / "Music"
    else:
        # Fallback for other systems (including Android)
        # Try common locations or fallback to home/Music
        music_dir = Path.home() / "Music"

    return music_dir


def create_download_directory(
    book_url: str, custom_folder: Path | None, author: str, book_title: str
) -> Path | None:
    """Create download directory with Audiobooks/Author/Book structure."""
    logging.debug(f"Custom folder provided: {custom_folder}")

    if custom_folder:
        # Use custom folder as base: custom/Audiobooks/Author/Book
        audiobooks_folder = Path(custom_folder).joinpath("Audiobooks")
        author_folder = audiobooks_folder.joinpath(author)
        download_folder = author_folder.joinpath(book_title)
    else:
        # Use platform-specific Music directory: Music/Audiobooks/Author/Book
        music_dir = get_default_music_directory()
        audiobooks_folder = music_dir.joinpath("Audiobooks")
        author_folder = audiobooks_folder.joinpath(author)
        download_folder = author_folder.joinpath(book_title)

    logging.info(f"Download folder: {download_folder}")

    try:
        download_folder.mkdir(parents=True, exist_ok=True)
        return download_folder
    except OSError as e:
        logging.exception(f"Error creating download folder: {e}")
        return None


def prepare_chapters(tracks: list[dict]) -> tuple[list[dict], dict]:
    """Prepare chapters list and headers for download.

    Args:
        tracks: List of track dictionaries from the JavaScript

    Returns:
        tuple: (chapters list, headers dict)
    """
    BASE_AUDIO_URL = "https://files01.freeaudiobooks.top/audio/"

    chapters = []
    for track in tracks:
        track_name = track.get("name", "").strip()
        chapter_link = track.get("chapter_link_dropbox", "").strip()

        if not chapter_link:
            logging.warning(f"Chapter '{track_name}' has no chapter_link_dropbox, skipping")
            continue

        # Build the full audio URL
        # The chapter_link_dropbox is like: "the-count-of-monte-cristo/1673923875661/Chapter 01.mp3"
        full_url = f"{BASE_AUDIO_URL}{quote(chapter_link)}"

        logging.debug(f"Chapter: {track_name} -> {full_url}")

        chapters.append(
            {
                "name": track_name,
                "url": full_url,
            }
        )

    # Headers for download requests
    headers = {
        "Referer": "https://galaxyaudiobook.com/",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
    }

    logging.info(f"Prepared {len(chapters)} chapters for download")

    return chapters, headers


def get_chapters(
    book_url: str,
    custom_folder: Path | None = None,
    verbose: bool = False,
    show_all_chapter_bars: bool = False,
    interactive: bool = True,
) -> None:
    """Get Chapters to download.

    Args:
        book_url: Link to the book.
        custom_folder: Custom folder set by user.
        verbose: Enable verbose logging.
        show_all_chapter_bars: Show all chapter progress bars permanently.
        interactive: Whether to show interactive prompts
    """

    logging.debug(f"Fetching chapters for book: {book_url}")

    # Extract slug from URL
    slug = parse_book_url(book_url)
    if not slug:
        return

    # Fetch the page HTML
    html = fetch_page_html(book_url)
    if not html:
        logging.error("Failed to fetch page HTML")
        return

    # Extract tracks from JavaScript
    tracks = extract_tracks_from_html(html)
    if not tracks:
        logging.error("No tracks found in the page")
        return

    # Extract author and book title from HTML
    author, book_title = extract_book_metadata_from_html(html, slug)

    # Create nested folder structure: Author/Book Title/
    download_folder = create_download_directory(
        book_url, custom_folder, author, book_title
    )
    if not download_folder:
        return

    # Prepare chapters and headers
    chapters, headers = prepare_chapters(tracks)
    if not chapters:
        logging.error("No valid chapters to download")
        return

    # Start downloading chapters
    download_all_chapters(
        chapters,
        headers,
        download_folder,
        book_title=book_title,
        author=author,
        verbose=verbose,
        show_all_chapter_bars=show_all_chapter_bars,
        interactive=interactive,
    )
