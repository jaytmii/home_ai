# home_ai

A private AI assistant that runs on my own server. It uses local models through Ollama, so conversations stay on my hardware and there are no per-use fees.

**Status:** Alpha. It works, but it's still in development.

[Read the full write-up](https://jaytmii.github.io/projects/home_ai/), including screenshots and test results.

## How it works

1. A routing model reads each request and asks a clarifying question if something is missing.
2. It passes the request to an agent that specializes in that area.
3. The agent answers, using web search, web pages or stock market data when it needs them.
4. An evaluator checks that the answer addresses the request. If it doesn't, the agent tries once more.
5. PostgreSQL stores the conversation, so the assistant can use it as context.

## Agents

| Agent | Model |
|---|---|
| Finance, news, shopping, food, general | `llama3.1:8b` |
| Writing, scheduling | `qwen2.5:7b` |

The router and evaluator also use `qwen2.5:7b`. Home, image and security agents are planned.

## Built with

Python, FastAPI, PostgreSQL, Ollama and SearXNG, with a plain HTML front end.

## Setup

You need:

- Python 3.12 or newer
- PostgreSQL 13 or newer
- [Ollama](https://ollama.com)
- [SearXNG](https://docs.searxng.org), with JSON turned on under `search.formats` in its settings

**1. Get the code and install the packages**

```bash
git clone https://github.com/jaytmii/home_ai.git
cd home_ai
pip install -r requirements.txt
```

**2. Download the models appropriate to your hardware**

```bash
ollama pull qwen2.5:7b
ollama pull llama3.1:8b
```

**3. Create a `.env` file** in the project folder with your own values:

```
DB_USER=your_user
DB_PASSWORD=your_password
DB_HOST=localhost
DB_PORT=5432
DB_NAME=home_ai
OLLAMA_URL=http://localhost:11434
SEARCHING_URL=http://localhost:8080
```

**4. Create the database, the tables and a user**

```bash
createdb -h localhost -U your_user home_ai
psql -h localhost -U your_user -d home_ai -f home_ai.sql
python create_user.py
```

**5. Start the app**

```bash
uvicorn main:app --port 8000
```

Open http://localhost:8000 and sign in.

home_ai is built for a private home network. Don't expose it to the internet as it is.

## Project layout

| Path | What it does |
|---|---|
| `main.py` | API routes, sign-in and chat sessions |
| `router.py` | Clarifying questions, choosing an agent and checking answers |
| `agents/` | One file for each specialist agent |
| `tools/` | Web search, web pages, stock data and time |
| `configs/` | Models, database, Ollama and password handling |
| `frontend/` | The web page |
| `tests/` | Scripts that compare models and check each part |
| `home_ai.sql` | Database tables |
| `docs/` | [Database schema reference](docs/home_ai_schema.md) |
