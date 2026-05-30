from __future__ import annotations

from dataclasses import dataclass
import re

from .tools import HouseholdTools, clean_text


@dataclass(frozen=True)
class MessageContext:
    channel: str
    sender: str
    display_name: str | None = None


@dataclass(frozen=True)
class AgentReply:
    text: str
    intent: str


class JarvisAgent:
    def __init__(self, tools: HouseholdTools) -> None:
        self.tools = tools

    def handle_message(self, message: str, context: MessageContext) -> AgentReply:
        original = clean_text(message) or ""
        normalized = original.lower()
        sender = context.display_name or context.sender

        if not original:
            return AgentReply("Send me a note, task, or question.", "empty")

        if self._is_help(normalized):
            return AgentReply(self.help_text(), "help")

        if self._asks_for_grocery_list(normalized):
            return AgentReply(self.tools.list_grocery_items(), "grocery.list")

        grocery_add = self._match_grocery_add(original)
        if grocery_add:
            return AgentReply(
                self.tools.add_grocery_item(grocery_add, requested_by=sender),
                "grocery.add",
            )

        grocery_complete = self._match_grocery_complete(original)
        if grocery_complete:
            return AgentReply(
                self.tools.complete_grocery_item(grocery_complete),
                "grocery.complete",
            )

        if self._asks_for_chores(normalized):
            return AgentReply(self.tools.list_chores(), "chores.list")

        chore = self._match_chore(original)
        if chore:
            return AgentReply(
                self.tools.log_chore(
                    chore["chore"], person=chore.get("person") or sender
                ),
                "chores.log",
            )

        if self._asks_for_events(normalized):
            return AgentReply(self.tools.list_events(), "events.list")

        event = self._match_event(original)
        if event:
            return AgentReply(
                self.tools.add_event(
                    event["title"], event_time=event.get("time"), created_by=sender
                ),
                "events.add",
            )

        if self._asks_for_gratitude(normalized):
            return AgentReply(self.tools.list_gratitude(), "gratitude.list")

        gratitude = self._match_gratitude(original)
        if gratitude:
            return AgentReply(
                self.tools.add_gratitude(gratitude, person=sender),
                "gratitude.add",
            )

        article = self._match_save_article(original)
        if article:
            return AgentReply(
                self.tools.save_article(
                    title=article["title"],
                    url=article.get("url"),
                    saved_by=sender,
                ),
                "articles.save",
            )

        article_search = self._match_article_search(original)
        if article_search:
            return AgentReply(
                self.tools.search_articles(article_search), "articles.search"
            )

        if "weather" in normalized:
            return AgentReply(self.tools.weather_status(), "weather.status")

        return AgentReply(self._fallback(original), "fallback")

    def help_text(self) -> str:
        return (
            "I can manage groceries, chores, events, gratitude, and saved articles. "
            "Try: add milk to grocery list; bought milk; log chore dishes by Mandar; "
            "add event dentist Monday 9am; gratitude: family dinner; "
            "save article https://example.com title; find articles meal."
        )

    def _is_help(self, normalized: str) -> bool:
        return normalized in {"help", "what can you do", "commands", "jarvis help"}

    def _asks_for_grocery_list(self, normalized: str) -> bool:
        return bool(
            re.search(
                r"\b(what'?s|what is|show|list|read).*\b(grocery|groceries|shopping)\b",
                normalized,
            )
        )

    def _match_grocery_add(self, text: str) -> str | None:
        patterns = [
            r"^(?:add|put|include)\s+(.+?)\s+(?:to|on)\s+(?:the\s+)?(?:grocery|shopping)(?:\s+list)?$",
            r"^(?:grocery|shopping)\s+(?:add|item)\s+(.+)$",
            r"^we need\s+(.+)$",
        ]
        return first_match_group(patterns, text)

    def _match_grocery_complete(self, text: str) -> str | None:
        patterns = [
            r"^(?:bought|got|picked up)\s+(.+)$",
            r"^(?:remove|delete|cross off|mark)\s+(.+?)\s+(?:from|off|done|bought).*(?:grocery|shopping|list)?$",
        ]
        return first_match_group(patterns, text)

    def _asks_for_chores(self, normalized: str) -> bool:
        return bool(re.search(r"\b(show|list|recent|what).*\bchores?\b", normalized))

    def _match_chore(self, text: str) -> dict[str, str] | None:
        patterns = [
            r"^log chore\s+(.+?)(?:\s+by\s+(.+))?$",
            r"^(.+?)\s+(?:did|completed|finished)\s+chore\s+(.+)$",
            r"^(.+?)\s+(?:did|completed|finished)\s+(.+)$",
        ]
        for pattern in patterns:
            match = re.match(pattern, text, flags=re.IGNORECASE)
            if not match:
                continue
            groups = [clean_text(group) for group in match.groups()]
            if pattern.startswith("^log"):
                return {"chore": groups[0] or "", "person": groups[1] or ""}
            return {"person": groups[0] or "", "chore": groups[1] or ""}
        return None

    def _asks_for_events(self, normalized: str) -> bool:
        return bool(re.search(r"\b(show|list|what).*\bevents?\b", normalized))

    def _match_event(self, text: str) -> dict[str, str] | None:
        match = re.match(
            r"^(?:add|remember|save)\s+event\s+(.+?)(?:\s+(?:at|on|for)\s+(.+))?$",
            text,
            flags=re.IGNORECASE,
        )
        if not match:
            return None
        title, time = [clean_text(group) for group in match.groups()]
        return {"title": title or "Untitled event", "time": time or ""}

    def _asks_for_gratitude(self, normalized: str) -> bool:
        return bool(
            re.search(r"\b(show|list|recent|read).*\bgratitude\b", normalized)
        )

    def _match_gratitude(self, text: str) -> str | None:
        patterns = [
            r"^gratitude\s*:\s*(.+)$",
            r"^grateful\s*:\s*(.+)$",
            r"^i(?:'m| am)\s+grateful\s+for\s+(.+)$",
        ]
        return first_match_group(patterns, text)

    def _match_save_article(self, text: str) -> dict[str, str] | None:
        match = re.match(
            r"^(?:save|remember)\s+(?:article\s+)?(https?://\S+)(?:\s+(.+))?$",
            text,
            flags=re.IGNORECASE,
        )
        if match:
            url, title = [clean_text(group) for group in match.groups()]
            return {"url": url or "", "title": title or url or "Saved article"}

        note_match = re.match(
            r"^(?:save|remember)\s+(?:article|note|knowledge)\s+(.+)$",
            text,
            flags=re.IGNORECASE,
        )
        if note_match:
            title = clean_text(note_match.group(1)) or "Saved note"
            return {"title": title}

        return None

    def _match_article_search(self, text: str) -> str | None:
        patterns = [
            r"^(?:find|search|recall)\s+(?:articles?|knowledge|notes?)\s+(?:about\s+)?(.+)$",
            r"^(?:find|search|recall)\s+(.+)$",
        ]
        return first_match_group(patterns, text)

    def _fallback(self, text: str) -> str:
        return (
            "I am not sure how to handle that yet, but I can work with groceries, "
            "chores, events, gratitude, and saved articles. Send 'help' for examples."
        )


def first_match_group(patterns: list[str], text: str) -> str | None:
    for pattern in patterns:
        match = re.match(pattern, text, flags=re.IGNORECASE)
        if match:
            return clean_text(match.group(1))
    return None
