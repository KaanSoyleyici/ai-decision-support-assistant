# AI Decision Support Assistant

Chat with an assistant about a fictional grant portfolio in plain English. Ask how many households a program reached, compare regions, or follow monthly credit allocations. Each answer includes a chart, a downloadable table, the SQL statement, and the database execution plan.

**Python · Streamlit · SQLite · Optional PostgreSQL and Groq**

![Monthly credit allocations, household counts, and a December peak of 159,075 credits](docs/monthly.png)

## Quick start

Use Python 3.11 in a virtual environment. The default demo runs locally without an API key, database server, or input files.

```bash
git clone https://github.com/KaanSoyleyici/ai-decision-support-assistant.git
cd ai-decision-support-assistant
python -m venv .venv
```

Activate the environment with `source .venv/bin/activate` on macOS or Linux, or `.\.venv\Scripts\Activate.ps1` in Windows PowerShell. Then run

```bash
python -m pip install -r requirements.txt
python -m streamlit run app.py --server.address 127.0.0.1
```

Open [localhost:8501](http://localhost:8501). Send a question in the chat box or click a suggested question. Each reply stays in the conversation with its own charts, table, and SQL. Click **New chat** to clear the session history and follow-up context. See the [installation guide](docs/setup.md) for optional services and troubleshooting.

## Try a conversation

| Question | What to look for |
| --- | --- |
| Show monthly credits and households in 2025 | Twelve months, with 1,472,885 credits in total |
| By region | The same measures across four regions |
| Add people | A distinct participant count alongside households and credits |
| Break down credits by program in September | A fresh analysis with a single month and three programs |

The local parser uses a small English vocabulary. It supports one grouping (month, region, or program) and up to one value per filter. Follow-ups such as **By region** and **Add people** inherit the previous successful plan. New standalone questions start fresh. Optional Groq mode accepts more varied phrasing within the same analysis schema.

![Follow-up question comparing credits and households by region](docs/regions.png)

## Architecture

```mermaid
flowchart TD
    UI["Streamlit · question and session context"]
    UI --> L["Local English parser"]
    UI -. "Opt-in" .-> G["Groq · JSON plan"]
    L --> V["Validate metrics, grouping and filters"]
    G --> V
    V --> C["Compile SQL with bound parameters"]
    C --> D{"Read-only query and EXPLAIN"}
    D --> S["SQLite · in-memory tables and view"]
    D --> P["PostgreSQL · indexed tables and materialized view"]
    S --> R["Grouped results and execution plan"]
    P --> R
    R --> O["Chart · table · CSV · SQL inspector"]
```

The model can propose a structured plan. The application selects the allowed columns and expressions, binds filter values separately, and executes the query. Open the **SQL & plan** tab under a reply to inspect how the database answered a question. The time shown covers query execution and fetching rows.

## Why the totals work

The seeded generator creates **1,600 fictional households** across three programs and four regions in 2025. A household grant appears on each enrolled person's record. For example, three members receiving a shared 90-credit grant produce three records but contribute just 90 credits.

- **People and households** use distinct identifiers within each result group. Adding monthly counts can count the same person more than once.
- **Credits** use one amount per program, month, and household. Two different households receiving equal amounts both contribute.
- **Combined metrics** are aggregated independently before merging by group. This prevents a many-to-many join from multiplying grants.

## Verification

```bash
python -m unittest -v
```

The tests exercise the chat interface and compare SQL totals with a separate Python calculation, check follow-up behavior and parameter binding, and validate a simulated model response. They require no provider account or PostgreSQL instance.

| File | Responsibility |
| --- | --- |
| [app.py](app.py) | Chat history, follow-up suggestions, charts, CSV export, and query inspection |
| [analysis_engine.py](analysis_engine.py) | Planning, validation, SQL generation, and execution |
| [demo.py](demo.py) | Synthetic records, SQLite setup, and optional PostgreSQL installation |
| [test_analysis.py](test_analysis.py) | Offline regression tests |

## Privacy and scope

This educational demo uses synthetic records and arbitrary credit units. It has no file upload, personal data connector, or persistent chat log. Local mode processes questions on the host. Enabling Groq sends the question and relevant prior plan to the provider. Keep prompts fictional. The app has no authentication layer and is intended for local use.
