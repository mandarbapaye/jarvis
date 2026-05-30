const form = document.querySelector("#chat-form");
const input = document.querySelector("#chat-input");
const messages = document.querySelector("#messages");

const lists = {
  grocery: document.querySelector("#grocery-list"),
  events: document.querySelector("#event-list"),
  chores: document.querySelector("#chore-list"),
  gratitude: document.querySelector("#gratitude-list"),
  articles: document.querySelector("#article-list"),
};

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const text = input.value.trim();
  if (!text) return;

  appendMessage("You", text, "user");
  input.value = "";

  const response = await fetch("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message: text, sender: "dashboard" }),
  });
  const data = await response.json();
  appendMessage("Jarvis", data.reply, "jarvis");
  renderState(data.state);
});

async function loadState() {
  const response = await fetch("/api/state");
  renderState(await response.json());
}

function appendMessage(author, text, className) {
  const bubble = document.createElement("div");
  bubble.className = `message ${className}`;

  const label = document.createElement("span");
  label.textContent = author;

  const body = document.createElement("p");
  body.textContent = text;

  bubble.append(label, body);
  messages.appendChild(bubble);
  messages.scrollTop = messages.scrollHeight;
}

function renderState(state) {
  renderList(lists.grocery, state.grocery, (item) => {
    const quantity = item.quantity ? ` (${item.quantity})` : "";
    return `${item.item}${quantity}`;
  });
  renderList(lists.events, state.events, (item) => {
    const time = item.event_time ? ` (${item.event_time})` : "";
    return `${item.title}${time}`;
  });
  renderList(lists.chores, state.chores, (item) => {
    const person = item.person ? ` by ${item.person}` : "";
    return `${item.chore}${person}`;
  });
  renderList(lists.gratitude, state.gratitude, (item) => {
    const person = item.person ? `${item.person}: ` : "";
    return `${person}${item.entry}`;
  });
  renderList(lists.articles, state.articles, (item) => {
    return item.url ? `${item.title} - ${item.url}` : item.title;
  });
}

function renderList(node, items, format) {
  node.textContent = "";
  if (!items || items.length === 0) {
    const empty = document.createElement("li");
    empty.className = "empty";
    empty.textContent = "Nothing yet";
    node.appendChild(empty);
    return;
  }

  for (const item of items) {
    const li = document.createElement("li");
    li.textContent = format(item);
    node.appendChild(li);
  }
}

loadState();
