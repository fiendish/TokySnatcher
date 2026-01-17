from dataclasses import dataclass
from typing import Optional, List
import questionary
import requests
from bs4 import BeautifulSoup

from rich.console import Console


@dataclass
class SearchResult:
    """Represents a single search result."""

    title: str
    full_url: str


class SearchResultFormatter:
    """Handles formatting and display of search results."""

    @staticmethod
    def get_display_choices(results: List[SearchResult]) -> tuple:
        """Generate display choices for interactive selection."""
        titles = []
        urls = []

        for result in results:
            titles.append(f"📓 {result.title}")
            urls.append(result.full_url)

        # Add interactive options
        titles.extend(["🔍 Search again", "❌ Exit"])
        urls.extend(["search_again", "exit"])

        return titles, urls


def fetch_results(query: str) -> List[SearchResult]:
    """Fetch search results from galaxyaudiobook.com."""
    SEARCH_URL = "https://galaxyaudiobook.com/search-audiobooks.php"

    params = {"s": query}

    try:
        response = requests.get(SEARCH_URL, params=params, timeout=30)
        response.raise_for_status()

        # Parse HTML to extract search results
        soup = BeautifulSoup(response.text, "html.parser")
        results = []

        # Find all audiobook links in the search results
        # This will need to be adjusted based on the actual HTML structure
        # Common patterns: looking for links that point to audiobook pages
        for link in soup.find_all("a", href=True):
            href = link["href"]

            # Filter for audiobook page links (not search, home, category pages, etc.)
            if (
                "galaxyaudiobook.com" in href
                and "/search" not in href
                and "/category" not in href
                and "/tag" not in href
                and "galaxyaudiobook-home" not in href
                and "free-audiobooks" not in href
                and href != "https://galaxyaudiobook.com/"
                and href != "https://galaxyaudiobook.com"
            ):
                # Get the title from link text or title attribute
                title = link.get_text(strip=True) or link.get("title", "Unknown Title")

                # Ensure full URL
                if not href.startswith("http"):
                    href = f"https://galaxyaudiobook.com{href}"

                # Avoid duplicates and empty titles
                if title and not any(r.full_url == href for r in results):
                    results.append(SearchResult(title=title, full_url=href))

        return results

    except requests.RequestException as e:
        print(f"Error fetching search results: {e}")
        return []


def search_book(query: Optional[str] = None, interactive: bool = True) -> Optional[str]:
    """Search for books on galaxyaudiobook.com."""

    while True:
        if query is None:
            query = input("Enter search query: ").strip()

        console = Console()

        # Show spinner while searching
        with console.status("[bold green]Searching...[/]", spinner="dots"):
            results = fetch_results(query)

        if not results:
            console.print("No results found. Exiting...")
            return None

        if not interactive:
            # Display results
            console.print("Search results:")
            for i, result in enumerate(results, 1):
                console.print(f"{i}. 📖 {result.title}")
            return results[0].full_url if results else None

        # Get user choice
        formatter = SearchResultFormatter()
        choices, actions = formatter.get_display_choices(results)

        choice = questionary.select("Choose action:", choices=choices).ask()

        if choice is None:
            print("No selection made. Exiting...")
            return None

        idx = choices.index(choice)
        action = actions[idx]

        if action == "search_again":
            query = None
            continue
        elif action == "exit":
            print("Exiting...")
            return None
        else:
            # Selected a book - action is the full_url
            return action
