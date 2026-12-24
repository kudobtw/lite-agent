<div align="center">

# 🐋 Lite Agent

**A lightweight personal AI agent that lives in your chats.**

Run it on your own machine, connect your favorite OpenAI-compatible model, and talk to your agent through Discord or
Telegram.

![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![Version](https://img.shields.io/badge/version-1.0.0-38BDF8)
![Async](https://img.shields.io/badge/runtime-asyncio-0EA5E9)

[Quick Start](#quick-start) · [Features](#features) · [Workspace](#workspace)

</div>

## ✨ Features

- 💬 **Chat where you already are.** Connect Discord, Telegram, or both.
- 🧠 **Persistent memory.** Remember conversations, user preferences, and important information across restarts.
- 🛠️ **Built-in tools.** Search the web, read pages, manage workspace files, and recall past conversations.
- ⚡ **Asynchronous runtime.** Process independent conversations and tool calls concurrently.
- 🔌 **Flexible inference.** Use OpenAI or an OpenAI-compatible Chat Completions API.
- 🪶 **Lightweight by design.** Local file storage, a modular Python architecture, and no separate database service.

## 🚀 Quick Start

**Prerequisites:** Python 3.13, [uv](https://docs.astral.sh/uv/), a model API key, and a Discord or Telegram bot token.

### 1. Install

Clone this repository and run the following command from its root:

```bash
uv tool install .
```

If the executable is not available on your PATH, run:

```bash
uv tool update-shell
```

Then restart your terminal.

### 2. Configure

```bash
lite-agent onboard
```

Follow the interactive setup to configure your model, credentials, and messaging channels.

### 3. Launch

```bash
lite-agent gateway
```

Your agent is now ready to use. 🐋

## 🤖 Model Providers

| Provider          | API endpoint                              |
|-------------------|-------------------------------------------|
| OpenAI            | `https://api.openai.com/v1`               |
| OpenAI-compatible | Your provider's Chat Completions base URL |

Lite Agent uses one configured model at a time. Set the model identifier and endpoint during onboarding.

## 💬 Channels

| Channel  | Supported       |
|----------|-----------------|
| Discord  | Direct messages |
| Telegram | Private chats   |

Both channels support authorized-user allowlists.
Select the channels you want during onboarding and provide their respective bot tokens.

## 📂 Workspace

Your agent's data lives in `~/.lite-agent/`.

```text
~/.lite-agent/
├── lite-agent.json
├── credentials.json
├── sessions/
└── workspace/
    ├── AGENTS.md
    ├── SOUL.md
    ├── USER.md
    ├── MEMORY.md
    └── files/
```

Make your agent your own by editing `SOUL.md` for its personality and `AGENTS.md` for its instructions.
Conversation history, user preferences, and memories persist locally.

---

## 🛠️ Maintainers

Lite-Agent is maintained by [kudobtw](https://github.com/kudobtw)
This is mostly just a side project, it won't get many updates.

## 🤝 Contributing

Contributions are welcome!
Whether you're fixing bugs, improving documentation, or proposing new features, your help is appreciated.

To get started:

1. Fork the repository.
2. Create a branch for your changes.
3. Set up the development environment using `uv sync`.
4. Implement and test your changes.
5. Submit a pull request.

For significant architectural changes or new features, please open an issue first to discuss your proposal.

Keep contributions consistent with Lite Agent's philosophy: simplicity, modularity, and readability.

## 💙 Contributors

Thank you to everyone who contributes to Lite Agent and helps make it better.
