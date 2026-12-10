const form = document.querySelector("#ask-form");
const input = document.querySelector("#question-input");
const messages = document.querySelector("#messages");
const conversation = document.querySelector("#conversation");
const welcome = document.querySelector("#welcome");
const sendButton = document.querySelector("#send-button");
const clearButton = document.querySelector("#clear-chat");
const statusBox = document.querySelector("#index-status");
const statusText = document.querySelector("#index-status-text");

let busy = false;

function scrollToLatest() {
  conversation.scrollTo({ top: conversation.scrollHeight, behavior: "smooth" });
}

function setBusy(value) {
  busy = value;
  sendButton.disabled = value;
  input.disabled = value;
  clearButton.disabled = value;
  sendButton.querySelector("span").textContent = value ? "Thinking" : "Ask";
}

function addMessage(role, text, sources = [], isError = false) {
  const row = document.createElement("article");
  row.className = `message ${role}${isError ? " error" : ""}`;

  if (role === "assistant") {
    const avatar = document.createElement("div");
    avatar.className = "assistant-avatar";
    avatar.setAttribute("aria-hidden", "true");
    avatar.textContent = "M";
    row.append(avatar);
  }

  const body = document.createElement("div");
  body.className = "message-body";
  const label = document.createElement("div");
  label.className = "message-label";
  label.textContent = role === "user" ? "You" : isError ? "Could not answer" : "Study Companion";
  const bubble = document.createElement("div");
  bubble.className = "bubble";
  bubble.textContent = text;
  body.append(label, bubble);

  if (sources.length) {
    const sourceList = document.createElement("div");
    sourceList.className = "source-list";
    for (const source of sources) {
      const chip = document.createElement("span");
      chip.className = "source-chip";
      const page = document.createElement("strong");
      page.textContent = `Page ${source.page}`;
      const kind = document.createElement("span");
      kind.textContent = source.label || source.kind;
      chip.append(page, kind);
      if (source.section) {
        const section = document.createElement("span");
        section.className = "source-section";
        section.textContent = source.section;
        chip.append(section);
      }
      sourceList.append(chip);
    }
    body.append(sourceList);
  }

  if (role === "assistant" && !isError) {
    const copy = document.createElement("button");
    copy.className = "copy-answer";
    copy.type = "button";
    copy.textContent = "Copy answer";
    copy.addEventListener("click", async () => {
      await navigator.clipboard.writeText(text);
      copy.textContent = "Copied";
      window.setTimeout(() => { copy.textContent = "Copy answer"; }, 1400);
    });
    body.append(copy);
  }

  row.append(body);
  messages.append(row);
  scrollToLatest();
  return row;
}

function addTypingIndicator() {
  const row = document.createElement("article");
  row.className = "message assistant";
  row.id = "typing-indicator";
  row.innerHTML = '<div class="assistant-avatar" aria-hidden="true">M</div><div class="message-body"><div class="message-label">Study Companion</div><div class="bubble typing" role="status" aria-label="Thinking"><i></i><i></i><i></i></div></div>';
  messages.append(row);
  scrollToLatest();
  return row;
}

function friendlyError(status, detail) {
  let message = "";
  if (typeof detail === "string") {
    message = detail;
  } else if (Array.isArray(detail)) {
    message = detail.map((item) => item?.msg).filter(Boolean).join(" ");
  } else if (detail && typeof detail === "object") {
    message = detail.msg || detail.message || "";
  }
  if (status === 422 && message) {
    return message.toLowerCase().includes("at least 1 character")
      ? "Type a message before sending."
      : "Please check the question and try again.";
  }
  if (message.includes("LLM_API_KEY")) {
    return "The Gemini API key is missing. Add it to .env and restart the server.";
  }
  if (message.toLowerCase().includes("index")) {
    return "The book index is not ready. In the project terminal, run: python -m app.build_index build";
  }
  if (message.includes("HTTP 503") || status === 502) {
    return "Gemini is temporarily unavailable. Wait a little, then try again.";
  }
  if (message.includes("Unsupported LLM_PROVIDER")) {
    return "The language model provider is not configured. Check LLM_PROVIDER in .env.";
  }
  return message || "Something went wrong. Please try again.";
}

async function ask(question) {
  const cleanQuestion = question.trim();
  if (!cleanQuestion || busy) return;

  welcome.hidden = true;
  addMessage("user", cleanQuestion);
  input.value = "";
  input.style.height = "auto";
  setBusy(true);
  const typing = addTypingIndicator();

  try {
    const response = await fetch("/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question: cleanQuestion, top_k: 5 }),
    });
    const data = await response.json();
    typing.remove();
    if (!response.ok) {
      addMessage("assistant", friendlyError(response.status, data.detail), [], true);
      return;
    }
    addMessage("assistant", data.answer, data.sources || []);
  } catch (_error) {
    typing.remove();
    addMessage("assistant", "Could not reach the local server. Check that it is running, then try again.", [], true);
  } finally {
    setBusy(false);
    input.focus();
  }
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  ask(input.value);
});

input.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    form.requestSubmit();
  }
});

input.addEventListener("input", () => {
  input.style.height = "auto";
  input.style.height = `${Math.min(input.scrollHeight, 130)}px`;
});

document.querySelectorAll(".suggestion").forEach((button) => {
  button.addEventListener("click", () => ask(button.dataset.question || ""));
});

clearButton.addEventListener("click", () => {
  messages.replaceChildren();
  welcome.hidden = false;
  input.focus();
});

fetch("/health")
  .then((response) => response.json())
  .then((health) => {
    const ready = health.status === "ok";
    statusBox.classList.toggle("ready", ready);
    statusBox.classList.toggle("unready", !ready);
    statusText.textContent = ready
      ? `Book ready · ${health.index_chunks} searchable passages`
      : "Book index needs setup";
  })
  .catch(() => {
    statusBox.classList.add("unready");
    statusText.textContent = "Could not check book index";
  });
