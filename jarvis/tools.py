from __future__ import annotations

from urllib.parse import urlparse

from .storage import JarvisStore


class HouseholdTools:
    def __init__(self, store: JarvisStore, home_location: str = "") -> None:
        self.store = store
        self.home_location = home_location

    def add_grocery_item(
        self, item: str, requested_by: str | None = None, quantity: str | None = None
    ) -> str:
        saved = self.store.add_grocery_item(
            clean_text(item), clean_text(quantity), clean_text(requested_by)
        )
        quantity_text = f" ({saved['quantity']})" if saved.get("quantity") else ""
        return f"Added {saved['item']}{quantity_text} to the grocery list."

    def list_grocery_items(self) -> str:
        items = self.store.list_grocery_items()
        if not items:
            return "The grocery list is empty."
        names = [
            f"{row['item']} ({row['quantity']})" if row.get("quantity") else row["item"]
            for row in items
        ]
        return "Grocery list: " + ", ".join(names) + "."

    def complete_grocery_item(self, item: str) -> str:
        completed = self.store.complete_grocery_item(clean_text(item))
        if completed is None:
            return f"I could not find {item} on the open grocery list."
        return f"Marked {completed['item']} as bought."

    def log_chore(
        self, chore: str, person: str | None = None, notes: str | None = None
    ) -> str:
        saved = self.store.log_chore(
            clean_text(chore), clean_text(person), clean_text(notes)
        )
        if saved.get("person"):
            return f"Logged {saved['chore']} for {saved['person']}."
        return f"Logged chore: {saved['chore']}."

    def list_chores(self) -> str:
        chores = self.store.list_chores(5)
        if not chores:
            return "No chores have been logged yet."
        parts = []
        for row in chores:
            owner = f" by {row['person']}" if row.get("person") else ""
            parts.append(f"{row['chore']}{owner}")
        return "Recent chores: " + "; ".join(parts) + "."

    def add_event(
        self,
        title: str,
        event_time: str | None = None,
        created_by: str | None = None,
    ) -> str:
        saved = self.store.add_event(
            clean_text(title),
            clean_text(event_time),
            created_by=clean_text(created_by),
        )
        when = f" ({saved['event_time']})" if saved.get("event_time") else ""
        return f"Remembered event: {saved['title']}{when}."

    def list_events(self) -> str:
        events = self.store.list_events(5)
        if not events:
            return "I do not have any family events saved yet."
        parts = []
        for row in events:
            when = f" ({row['event_time']})" if row.get("event_time") else ""
            parts.append(f"{row['title']}{when}")
        return "Saved events: " + "; ".join(parts) + "."

    def add_gratitude(self, entry: str, person: str | None = None) -> str:
        saved = self.store.add_gratitude(clean_text(entry), clean_text(person))
        who = f" for {saved['person']}" if saved.get("person") else ""
        return f"Saved gratitude{who}: {saved['entry']}"

    def list_gratitude(self) -> str:
        entries = self.store.list_gratitude(5)
        if not entries:
            return "No gratitude entries yet."
        parts = []
        for row in entries:
            who = f"{row['person']}: " if row.get("person") else ""
            parts.append(f"{who}{row['entry']}")
        return "Recent gratitude: " + "; ".join(parts) + "."

    def save_article(
        self,
        title: str,
        url: str | None = None,
        summary: str | None = None,
        tags: str | None = None,
        saved_by: str | None = None,
    ) -> str:
        title = clean_text(title) or title_from_url(url) or "Saved article"
        saved = self.store.save_article(
            title=title,
            url=clean_text(url),
            summary=clean_text(summary),
            tags=clean_text(tags),
            saved_by=clean_text(saved_by),
        )
        if saved.get("url"):
            return f"Saved article: {saved['title']} - {saved['url']}"
        return f"Saved note: {saved['title']}."

    def search_articles(self, query: str) -> str:
        results = self.store.search_articles(clean_text(query), limit=5)
        if not results:
            return f"I did not find saved articles matching {query}."
        parts = []
        for row in results:
            suffix = f" - {row['url']}" if row.get("url") else ""
            parts.append(f"{row['title']}{suffix}")
        return "Found: " + "; ".join(parts) + "."

    def weather_status(self) -> str:
        if not self.home_location:
            return (
                "Weather is not connected yet. Set JARVIS_HOME_LOCATION first, "
                "then we can wire a weather provider behind this tool."
            )
        return (
            f"Weather for {self.home_location} is ready to be connected. "
            "The provider hook is in place for the next milestone."
        )


def clean_text(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = " ".join(str(value).strip().split())
    return cleaned or None


def title_from_url(url: str | None) -> str | None:
    if not url:
        return None
    parsed = urlparse(url)
    if parsed.netloc:
        return parsed.netloc + parsed.path
    return None
