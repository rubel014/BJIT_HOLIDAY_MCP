# Holiday MCP server

Read-only MCP server that fetches an authenticated CSV holiday feed. It exposes two tools, two resources, and two reusable prompts.

# MCP Chat

MCP Chat is a command-line interface application that enables interactive chat capabilities with AI models through the Anthropic API. The application supports document retrieval, command-based prompts, and extensible tool integrations via the MCP (Model Control Protocol) architecture.

## Prerequisites

- Python 3.9+
- Anthropic API Key

## Setup

### Step 1: Configure the environment variables

1. Edit `.env` and set `HOLIDAY_API_URL`, `HOLIDAY_API_USERNAME`, and `HOLIDAY_API_PASSWORD`. If you were given only the Base64 portion of an `Authorization: Basic <token>` header, set `HOLIDAY_API_BASIC_TOKEN` instead; do not include the word `Basic`. In either case, credentials are sent over HTTPS. Never commit `.env` or paste real credentials into source code.

```
ANTHROPIC_API_KEY=""  # Enter your Anthropic API secret key
```
For using Fir Claude bridge instead of ANTHROPIC_API_KEY
```
CLAUDE_BRIDGE_URL= ""   # Enter your Fir Claude bridge URL
```

### Step 2: Install dependencies

#### Option 1: Setup with uv (Recommended)

[uv](https://github.com/astral-sh/uv) is a fast Python package installer and resolver.

1. Install uv, if not already installed:

```bash
pip install uv
```

2. Create and activate a virtual environment:

```bash
uv venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
```

3. Install dependencies:

```bash
uv pip install -e .
```

4. Run the project

```bash
uv run main.py
```

#### Option 2: Setup without uv

1. Create and activate a virtual environment:

```bash
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
```

2. Install dependencies:

```bash
pip install anthropic python-dotenv prompt-toolkit "mcp[cli]==1.8.0"
```

3. Run the project

```bash
python main.py
```

## Usage

### Basic Interaction

Simply type your message and press Enter to chat with the model.

### Document Retrieval

Use the @ symbol followed by a document ID to include document content in your query:

```
> Tell me about @deposition.md
```

### Commands

Use the / prefix to execute commands defined in the MCP server:

```
> /summarize deposition.md
```

Commands will auto-complete when you press Tab.

## Development

### Adding New Documents

Edit the `mcp_server.py` file to add new documents to the `docs` dictionary.

### Implementing MCP Features

To fully implement the MCP features:

1. Complete the TODOs in `mcp_server.py`
2. Implement the missing functionality in `mcp_client.py`

### Linting and Typing Check

There are no lint or type checks implemented.




