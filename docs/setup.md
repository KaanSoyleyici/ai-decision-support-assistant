# Installation and configuration

## Local demo

Use Python 3.11 and a terminal in the repository root. Keep the virtual environment and all credentials outside version control.

### Windows PowerShell

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest -v
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1
```

### macOS and Linux

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest -v
python -m streamlit run app.py --server.address 127.0.0.1
```

Visit [the local app](http://localhost:8501). Send a question at the bottom of the chat. Use **Table** to export a reply, **SQL & plan** to inspect the query, and **New chat** to reset the conversation. Use Ctrl+C in the terminal to stop the server. SQLite rebuilds a deterministic ledger in memory for each analysis. No local database file is required.

## Optional AI planner

1. Copy `.env.example` to `.env` in the repository root.
2. Set `GROQ_API_KEY` and `GROQ_MODEL` for a model available to your account that supports JSON object responses.
3. Restart Streamlit. Enable **Use Groq for planning** to send a question and optional prior analysis plan to the provider.

The response must match the allowed dimensions and metrics. Model output is never executed as SQL. Disable the toggle to keep questions local. Do not put credentials in prompts, screenshots, or commits.

## Optional PostgreSQL backend

Use an empty, dedicated demo database. The steps below refer to two separate roles. The setup role needs schema creation privileges. The application role only needs read access. Use your database administration tools to create the database and roles first.

1. Install the PostgreSQL dependencies in the active virtual environment with `python -m pip install -r requirements-postgres.txt`.
2. Set the temporary environment variable `DEMO_SETUP_DSN` for the setup role in your shell. Use your local credential manager or PostgreSQL password file. The installer reads the process environment directly.
3. Run `python demo.py`. This creates the `decision_demo` schema, seeds synthetic enrollment records, and creates a grant materialized view and indexes. The transaction fails if the schema already exists.
4. As the schema owner, grant the application role access. Replace `demo_reader` with your read-only role name.

```sql
GRANT USAGE ON SCHEMA decision_demo TO demo_reader;
GRANT SELECT ON decision_demo.enrollment, decision_demo.grants TO demo_reader;
```

5. Remove `DEMO_SETUP_DSN` from the shell. Set `DEMO_POSTGRES_DSN` in the local `.env` to the reader connection string, for example `dbname=grant_demo user=demo_reader host=localhost`. Restart Streamlit. Verify the backend label shows PostgreSQL.

The demo ledger is static. If you edit the synthetic records, run `REFRESH MATERIALIZED VIEW decision_demo.grants` as the owner before comparing the results. Clear `DEMO_POSTGRES_DSN` and restart to return to SQLite.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Unsupported question | Select a suggested question and use one grouping at a time. The demo only covers 2025. |
| Missing AI toggle | Both Groq variables must be set before starting the app. |
| Connection error | Check the reader role and its grants, or clear the optional settings and try SQLite. |
| Port 8501 is busy | Add `--server.port 8502` to the launch command and visit port 8502. |
| Different Python environments | Use the same Python executable for installing packages, testing, and starting Streamlit. |
