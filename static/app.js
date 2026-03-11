const form = document.getElementById("chat-form");
const textarea = document.getElementById("message");
const sendButton = document.getElementById("send-button");
const messagesRoot = document.getElementById("messages");
const statusNode = document.getElementById("status");
const template = document.getElementById("message-template");

function escapeHtml(value) {
  return value
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
}

function renderInlineMarkdown(value) {
  return escapeHtml(value)
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
}

function renderMarkdown(value) {
  const lines = value.replaceAll("\r\n", "\n").replaceAll("\r", "\n").split("\n");
  const blocks = [];
  let paragraphLines = [];
  let unorderedItems = [];
  let orderedItems = [];

  const flushParagraph = () => {
    if (!paragraphLines.length) {
      return;
    }
    const content = paragraphLines.map(renderInlineMarkdown).join("<br>");
    blocks.push(`<p>${content}</p>`);
    paragraphLines = [];
  };

  const flushUnorderedList = () => {
    if (!unorderedItems.length) {
      return;
    }
    blocks.push(`<ul>${unorderedItems.map((item) => `<li>${item}</li>`).join("")}</ul>`);
    unorderedItems = [];
  };

  const flushOrderedList = () => {
    if (!orderedItems.length) {
      return;
    }
    blocks.push(`<ol>${orderedItems.map((item) => `<li>${item}</li>`).join("")}</ol>`);
    orderedItems = [];
  };

  const flushAll = () => {
    flushParagraph();
    flushUnorderedList();
    flushOrderedList();
  };

  for (const rawLine of lines) {
    const line = rawLine.trim();
    if (!line) {
      if (paragraphLines.length) {
        flushParagraph();
      }
      continue;
    }

    const headingMatch = line.match(/^(#{1,6})\s+(.+)$/);
    if (headingMatch) {
      flushAll();
      const level = Math.min(headingMatch[1].length + 2, 6);
      blocks.push(`<h${level}>${renderInlineMarkdown(headingMatch[2])}</h${level}>`);
      continue;
    }

    const standaloneBoldMatch = line.match(/^\*\*(.+?)\*\*$/);
    if (standaloneBoldMatch) {
      flushAll();
      blocks.push(`<h3>${renderInlineMarkdown(standaloneBoldMatch[1])}</h3>`);
      continue;
    }

    const unorderedMatch = line.match(/^[-*]\s+(.+)$/);
    if (unorderedMatch) {
      flushParagraph();
      flushOrderedList();
      unorderedItems.push(renderInlineMarkdown(unorderedMatch[1]));
      continue;
    }

    const orderedMatch = line.match(/^\d+\.\s+(.+)$/);
    if (orderedMatch) {
      flushParagraph();
      flushUnorderedList();
      orderedItems.push(renderInlineMarkdown(orderedMatch[1]));
      continue;
    }

    flushUnorderedList();
    flushOrderedList();
    paragraphLines.push(line);
  }

  flushAll();
  return blocks.join("") || "<p></p>";
}

function setMessageContent(body, role, content) {
  if (role === "assistant") {
    body.dataset.rawContent = content;
    body.classList.add("message-body-rich");
    body.innerHTML = renderMarkdown(content);
    return;
  }

  body.textContent = content;
}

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
  setMessageContent(body, role, content);
  removeEmptyState();
  messagesRoot.appendChild(node);
  scrollToBottom();
  return node;
}

function showThinkingState(body) {
  body.textContent = "";
  body.classList.add("message-body-thinking");

  const indicator = document.createElement("div");
  indicator.className = "thinking-indicator";
  indicator.setAttribute("aria-label", "Normik przygotowuje odpowiedz");

  const spinner = document.createElement("span");
  spinner.className = "thinking-spinner";
  spinner.setAttribute("aria-hidden", "true");

  const skeleton = document.createElement("div");
  skeleton.className = "thinking-skeleton";

  for (let index = 0; index < 3; index += 1) {
    const line = document.createElement("span");
    line.className = "thinking-line";
    skeleton.appendChild(line);
  }

  indicator.append(spinner, skeleton);
  body.appendChild(indicator);
}

function clearThinkingState(body) {
  body.classList.remove("message-body-thinking");
  const indicator = body.querySelector(".thinking-indicator");
  if (indicator) {
    indicator.remove();
  }
}

function setBusy(isBusy) {
  textarea.disabled = isBusy;
  sendButton.disabled = isBusy;
}

function attachSources(node, items) {
  const block = node.querySelector(".sources-block");
  const list = node.querySelector(".sources");
  list.innerHTML = "";
  if (!items || !items.length) {
    block.classList.add("hidden");
    return;
  }
  for (const item of items) {
    const li = document.createElement("li");
    li.textContent = `${item.source} · s.${item.page}`;
    list.appendChild(li);
  }
  block.classList.remove("hidden");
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
  showThinkingState(assistantBody);
  let response;
  let hasReceivedToken = false;

  try {
    response = await fetch("/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message }),
    });
  } catch (_error) {
    clearThinkingState(assistantBody);
    assistantBody.textContent = "Nie udało się wysłać zapytania.";
    statusNode.textContent = "Błąd";
    setBusy(false);
    return;
  }

  if (!response.ok) {
    clearThinkingState(assistantBody);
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
    if (!hasReceivedToken) {
      clearThinkingState(assistantBody);
      hasReceivedToken = true;
    }
    assistantBody.dataset.rawContent = `${assistantBody.dataset.rawContent || ""}${data.text}`;
    assistantBody.innerHTML = renderMarkdown(assistantBody.dataset.rawContent);
    scrollToBottom();
  });

  stream.addEventListener("sources", (streamEvent) => {
    const data = JSON.parse(streamEvent.data);
    attachSources(assistantNode, data.items);
    scrollToBottom();
  });

  stream.addEventListener("done", () => {
    if (!hasReceivedToken) {
      clearThinkingState(assistantBody);
    }
    statusNode.textContent = "Gotowy";
    stream.close();
    setBusy(false);
    textarea.focus();
  });

  stream.addEventListener("failure", (streamEvent) => {
    clearThinkingState(assistantBody);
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
      clearThinkingState(assistantBody);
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
