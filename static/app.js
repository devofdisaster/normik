const form = document.getElementById("chat-form");
const textarea = document.getElementById("message");
const sendButton = document.getElementById("send-button");
const messagesRoot = document.getElementById("messages");
const statusNode = document.getElementById("status");
const template = document.getElementById("message-template");

function scrollToBottom() {
  messagesRoot.scrollTop = messagesRoot.scrollHeight;
}

function removeEmptyState() {
  const emptyState = document.getElementById("empty-state");
  if (emptyState) {
    emptyState.remove();
  }
}

function createMessage(role, content) {
  const node = template.content.firstElementChild.cloneNode(true);
  const header = node.querySelector("header");
  const body = node.querySelector(".message-body");
  node.classList.add(`message-${role}`);
  header.textContent = role === "user" ? "Ty" : "Normik";
  body.textContent = content;
  removeEmptyState();
  messagesRoot.appendChild(node);
  scrollToBottom();
  return node;
}

function setBusy(isBusy) {
  textarea.disabled = isBusy;
  sendButton.disabled = isBusy;
}

function attachSources(node, items) {
  const list = node.querySelector(".sources");
  list.innerHTML = "";
  if (!items || !items.length) {
    list.classList.add("hidden");
    return;
  }
  for (const item of items) {
    const li = document.createElement("li");
    li.textContent = `${item.source} · s.${item.page}`;
    list.appendChild(li);
  }
  list.classList.remove("hidden");
}

async function submitMessage(event) {
  event.preventDefault();
  const message = textarea.value.trim();
  if (!message) {
    return;
  }

  setBusy(true);
  statusNode.textContent = "Przygotowywanie zapytania";

  createMessage("user", message);
  const assistantNode = createMessage("assistant", "");
  const assistantBody = assistantNode.querySelector(".message-body");
  let response;

  try {
    response = await fetch("/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message }),
    });
  } catch (_error) {
    assistantBody.textContent = "Nie udało się wysłać zapytania.";
    statusNode.textContent = "Błąd";
    setBusy(false);
    return;
  }

  if (!response.ok) {
    assistantBody.textContent = "Nie udało się wysłać zapytania.";
    statusNode.textContent = "Błąd";
    setBusy(false);
    return;
  }

  textarea.value = "";
  const payload = await response.json();
  const stream = new EventSource(`/streams/${payload.stream_id}`);

  stream.addEventListener("status", (streamEvent) => {
    const data = JSON.parse(streamEvent.data);
    statusNode.textContent = data.message;
  });

  stream.addEventListener("token", (streamEvent) => {
    const data = JSON.parse(streamEvent.data);
    assistantBody.textContent += data.text;
    scrollToBottom();
  });

  stream.addEventListener("sources", (streamEvent) => {
    const data = JSON.parse(streamEvent.data);
    attachSources(assistantNode, data.items);
    scrollToBottom();
  });

  stream.addEventListener("done", () => {
    statusNode.textContent = "Gotowy";
    stream.close();
    setBusy(false);
    textarea.focus();
  });

  stream.addEventListener("failure", (streamEvent) => {
    try {
      const data = JSON.parse(streamEvent.data);
      assistantBody.textContent = data.message || "Nie udało się pobrać odpowiedzi.";
    } catch (_error) {
      assistantBody.textContent = "Nie udało się pobrać odpowiedzi.";
    }
    statusNode.textContent = "Błąd";
    stream.close();
    setBusy(false);
  });

  stream.onerror = () => {
    if (sendButton.disabled) {
      statusNode.textContent = "Połączenie przerwane";
      stream.close();
      setBusy(false);
    }
  };
}

form.addEventListener("submit", submitMessage);

textarea.addEventListener("keydown", (event) => {
  if (event.isComposing) {
    return;
  }

  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    if (!sendButton.disabled) {
      form.requestSubmit();
    }
  }
});
