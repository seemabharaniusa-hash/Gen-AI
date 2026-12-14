const form = document.querySelector("#chat-form");
const input = document.querySelector("#message-input");
const sendButton = document.querySelector("#send-button");
const conversation = document.querySelector("#conversation");
const clearButton = document.querySelector("#clear-chat");

const history = [];

function addMessage(role, text, options = {}) {
  const row = document.createElement("div");
  row.className = `message ${role === "user" ? "user-message" : "assistant-message"}`;
  if (options.pending) row.classList.add("pending");
  if (role === "assistant") {
    const avatar = document.createElement("div");
    avatar.className = "avatar";
    avatar.setAttribute("aria-hidden", "true");
    avatar.textContent = "✦";
    row.append(avatar);
  }

  const bubble = document.createElement("div");
  bubble.className = "bubble";
  bubble.textContent = text;
  row.append(bubble);
  conversation.append(row);
  conversation.scrollTop = conversation.scrollHeight;
  return row;
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const text = input.value.trim();
  if (!text || sendButton.disabled) return;

  input.value = "";
  input.style.height = "auto";
  history.push({ role: "user", content: text });
  addMessage("user", text);
  const pendingMessage = addMessage("assistant", "Thinking...", { pending: true });
  sendButton.disabled = true;

  try {
    const response = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ messages: history.slice(-20) }),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || "The request could not be completed.");

    pendingMessage.remove();
    history.push({ role: "assistant", content: result.reply });
    addMessage("assistant", result.reply);
    if (result.sources && result.sources.length) {
      addMessage("assistant", `Sources: ${result.sources.join(", ")}`);
    }
  } catch (error) {
    pendingMessage.remove();
    history.pop();
    addMessage("assistant", `Sorry, I couldn't reply. ${error.message}`);
  } finally {
    sendButton.disabled = false;
    input.focus();
  }
});

input.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    form.requestSubmit();
  }
});

input.addEventListener("input", () => {
  input.style.height = "auto";
  input.style.height = `${Math.min(input.scrollHeight, 140)}px`;
});

clearButton.addEventListener("click", () => {
  history.length = 0;
  conversation.replaceChildren();
  addMessage("assistant", "Hi! Ask me about payment due dates or terms in the loaded policy documents. I’ll tell you when the documents don’t have the answer.");
  input.focus();
});
