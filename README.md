# Cold Chain Logistics - FDE Learning Lab

A phased learning project that creates a deliberately old-fashioned SQL Server system first, then adds an AI assistant around it. It follows the supplied Phase 0-6 workflow and includes a fictional SOP PDF for the RAG exercise.

> **Training-only warning:** `Cold_Chain_SOP_Demo_v1.pdf` contains invented thresholds and procedures. It is not a food-safety standard, legal requirement, client policy, or basis for releasing cargo. Replace it with approved client SOPs before any real operation.

## What is included

- `data/source/data.txt`: the Kaggle source URL.
- `scripts/verify_dataset.py`: inspects the CSV header before loading it.
- `scripts/ingest_legacy_data.py`: maps the selected Kaggle columns to an intentionally untidy legacy SQL Server table.
- `scripts/setup_security_and_view.sql`: creates the clean FDE view and restricted agent login.
- `scripts/ingest_sop_pinecone.py`: extracts PDF/DOCX text, chunks it, creates a Pinecone index if needed, and ingests SOP chunks.
- `src/agent_tools.py`: SQL, current-weather, and SOP-retrieval tools. SQL is restricted to the approved FDE view.
- `src/orchestrator.py`: a LangGraph tool-calling workflow.
- `src/ui.py`: Streamlit chat interface.
- `scripts/create_audit_table.sql`: creates an append-only audit table and grants the agent identity an INSERT-only exception.
- `deployment/`: Docker, ODBC, and systemd examples.

The Kaggle dataset is **not** included. Download it separately and put the CSV at `data/source/dynamic_supply_chain_logistics_dataset.csv`.

## Architecture used in this learning version

```text
Dispatcher / Manager
        |
        v
Streamlit UI
        |
        v
LangGraph orchestrator
        |
        +---- SQL tool --------> SQL Server 2022 on DB EC2
        |                         `FDE_VIEWS.VW_ACTIVE_FLEET`
        |
        +---- SOP tool --------> Pinecone index
        |                         (SOP PDF/DOCX chunks)
        |
        +---- Weather tool ---> Open-Meteo current weather API
        |
        +---- Audit writer ---> SQL Server `FDE_VIEWS.AgentAuditLog`
```

### Important requirement conflict

Your earlier discovery answer said that everything must remain inside AWS. This exact learning sequence uses **Pinecone** (a separately operated vector service) and **Open-Meteo** (an external weather API). It is therefore AWS-hosted, but **not fully contained inside the AWS account/VPC**. The LLM setting can be `BEDROCK` (AWS-managed inference), `OLLAMA` (model on your EC2), or `OPENAI` (external API). For a strict AWS-only data boundary, replace Pinecone with an AWS vector option (for example, Bedrock Knowledge Bases with an AWS-backed vector store) and review the external weather integration/egress policy.

## Phase 0 - create the legacy system and ingest the data

### 0.1 Create the database EC2 instance

Suggested learning-lab configuration from your notes:

- Ubuntu Linux, x86-64
- `c7i-flex.large`
- 30 GiB gp3 EBS volume
- A dedicated VPC and security group

**Instance-size correction:** AWS lists `c7i-flex.large` as 2 vCPU and **4 GiB RAM**, not 8 GiB. Keep this instance dedicated to SQL Server for the learning lab; do not also load a large local LLM/embedding model onto it. If the database, ingestion and AI all share the host, memory pressure is likely. See the official AWS instance table linked in the companion instructions.

Security group inbound rules:

| Port | Source | Purpose |
|---|---|---|
| TCP 22 | Your current public IP `/32` | SSH administration |
| TCP 1433 | AI EC2 security group only | SQL from the separate AI host |

Do **not** expose TCP 1433 to `0.0.0.0/0`. If you need to connect from your Windows laptop, use the SSH tunnel below instead of opening SQL Server to the internet.

### 0.2 Install Docker on Ubuntu

SSH into the DB EC2 and run:

```bash
sudo apt update
sudo apt install -y ca-certificates curl
```

Install Microsoft ODBC Driver 18 on the machine that runs the Python ingestion script (this may be the DB EC2, AI EC2 or your laptop). On Ubuntu, use the included script; on Windows install the Microsoft ODBC Driver 18 MSI.

```bash
bash deployment/install_odbc18_ubuntu.sh
```

Then run the project script (it installs Docker Engine from Docker's Ubuntu repository):

```bash
bash deployment/install_docker_ubuntu.sh
newgrp docker
```

### 0.3 Create a strong SQL Server password

Do not reuse the sample password from the original notes. Generate a unique secret:

```bash
openssl rand -base64 32
```

Set it in the shell without committing it to Git:

```bash
export MSSQL_SA_PASSWORD='PASTE_YOUR_GENERATED_SECRET_HERE'
```

### 0.4 Start SQL Server 2022 in Docker

The supplied `deployment/run_sqlserver.sh` uses a named Docker volume so SQL data survives container recreation:

```bash
bash deployment/run_sqlserver.sh
```

Equivalent command:

```bash
docker volume create mssql_data

docker run \
  --name legacy-mssql \
  --hostname legacy-mssql \
  --restart unless-stopped \
  -e ACCEPT_EULA=Y \
  -e MSSQL_SA_PASSWORD="$MSSQL_SA_PASSWORD" \
  -p 1433:1433 \
  -v mssql_data:/var/opt/mssql \
  -d mcr.microsoft.com/mssql/server:2022-latest
```

Check startup:

```bash
docker ps
docker logs -f legacy-mssql
```

Wait until SQL Server reports that it is ready for client connections.

### 0.5 Download the Kaggle dataset

`data/source/data.txt` contains the requested Kaggle URL:

https://www.kaggle.com/datasets/datasetengineer/logistics-and-supply-chain-dataset

Download the CSV from Kaggle in your browser, or configure Kaggle API credentials and run:

```bash
python -m pip install kaggle
mkdir -p data/source
# Put your Kaggle API token at ~/.kaggle/kaggle.json and chmod 600 it.
kaggle datasets download -d datasetengineer/logistics-and-supply-chain-dataset \
  --unzip -p data/source
```

The ingestion script expects the file name `dynamic_supply_chain_logistics_dataset.csv`. If Kaggle gives you a different file name, use `--input path/to/actual_file.csv`.

### 0.6 Verify the CSV columns before ingestion

Run from the project root:

```bash
python -m venv .venv
source .venv/bin/activate      # Windows PowerShell: .venv\\Scripts\\Activate.ps1
pip install -r requirements.txt
python scripts/verify_dataset.py
```

The starter mapping follows the source project mapping:

| Kaggle source column | Legacy SQL column |
|---|---|
| `timestamp` | `TS_UTC` |
| `vehicle_gps_latitude` | `V_LAT` |
| `vehicle_gps_longitude` | `V_LON` |
| `iot_temperature` | `IOT_TEMP_VAL_C` |
| `cargo_condition_status` | `CGO_COND_CD` |
| `risk_classification` | `RISK_CLS_TXT` |
| `delay_probability` | `DELAY_PROB_DEC` |
| `port_congestion_level` | `PRT_CNG_LVL` |
| `route_risk_level` | `RT_RSK_IDX` |

If a field is missing, stop and inspect the actual file rather than guessing a replacement column. Edit `SOURCE_TO_LEGACY` in `scripts/ingest_legacy_data.py` only after verifying the data dictionary/header.

### 0.7 Configure `.env` and ingest

```bash
cp .env.example .env
# PowerShell: Copy-Item .env.example .env
```

Edit `.env` and set:

- `SQL_SERVER_HOST=127.0.0.1` if ingestion runs on the DB EC2.
- `SQL_ADMIN_PASSWORD` to the same strong SA password used by the container.
- `SQL_DATABASE=ColdChainDemo`.

Then run:

```bash
python scripts/ingest_legacy_data.py
```

The script creates `ColdChainDemo` if it does not exist and loads the mapped data into:

`dbo.TBL_SC_FLEET_HIST_RAW`

It refuses to overwrite an existing table by default. Use `--replace` only for a deliberate rebuild **before** re-running Phase 2, because rebuilding drops the FDE view and raw table:

```bash
python scripts/ingest_legacy_data.py --replace
```

The database is placed in `ColdChainDemo`, not `master`. `master` is a SQL Server system database and should not hold this learning project's application tables.

### 0.8 Connect from VS Code SQL Server extension

Install Microsoft's **SQL Server (mssql)** extension.

For a secure laptop connection, keep the SQL Server security group closed to your laptop and open an SSH tunnel:

```bash
ssh -i path/to/key.pem -N \
  -L 14330:127.0.0.1:1433 \
  ubuntu@DB_EC2_PUBLIC_IP
```

Keep that terminal open. In the VS Code connection profile use:

- Server: `localhost`
- Port: `14330`
- Authentication: SQL Login
- User: `sa`
- Password: your generated SA password
- Database: `ColdChainDemo`
- Trust server certificate: enabled for this local learning tunnel

If using an AI EC2 in the same VPC, set `SQL_SERVER_HOST` to the DB EC2 **private IP** and allow TCP 1433 only from the AI EC2 security group.

Verify:

```sql
SELECT COUNT(*) AS total_rows
FROM dbo.TBL_SC_FLEET_HIST_RAW;
```

## Phase 1 - create the dummy SOP and ingest to Pinecone

A fictional training SOP is included at:

`data/policy/Cold_Chain_SOP_Demo_v1.pdf`

It contains illustrative fresh/chilled/frozen temperature ranges, sensor checks, route deviation checks, Tier 1/Tier 2 escalation, and sample audit requirements. The values are deliberately labelled training-only.

1. Create a Pinecone account and a project/API key.
2. Copy the key into `.env` as `PINECONE_API_KEY`.
3. Choose an embedding provider:
   - `EMBEDDINGS_PROVIDER=LOCAL` uses `BAAI/bge-m3` (1024 dimensions) and downloads model weights to the machine running ingestion.
   - `EMBEDDINGS_PROVIDER=OPENAI` uses `text-embedding-3-small` (1536 dimensions) and requires `OPENAI_API_KEY`.
4. Run:

```bash
python scripts/ingest_sop_pinecone.py
```

The script creates the index if missing and refuses to delete/recreate an existing index when dimensions do not match. Use a new index name when changing embedding dimensions.

## Phase 2 - secure the legacy database with FDE views

1. Open `scripts/setup_security_and_view.sql` in VS Code.
2. Replace the placeholder password in the `CREATE LOGIN` statement with a new unique secret. Put the same value in `.env` as `SQL_AGENT_PASSWORD`.
3. Execute the script as the SQL administrator in the `ColdChainDemo` database.
4. Create a VS Code profile named `agent-fde-ro` using `USR_FDE_RO` and that password. Use `localhost:14330` if connecting through the SSH tunnel, or the private DB endpoint from an allowed AI EC2 host.

Run `scripts/test_agent_permissions.sql` as the agent user:

- Test 1 against `FDE_VIEWS.VW_ACTIVE_FLEET` should succeed.
- Test 2 against `dbo.TBL_SC_FLEET_HIST_RAW` should fail with permission denied.
- Test 3 is expected to succeed only after Phase 4 creates the audit table.

The view is called `VW_ACTIVE_FLEET` to match the tutorial terminology. The Kaggle CSV is a historical static dataset; it does **not** become real-time/live merely because the view has this name.

## Phase 3 - configure tools and LangGraph

Set `.env`:

- `SQL_SERVER_HOST` to `127.0.0.1` for a local tunnel, or the DB EC2 private IP for the AI EC2.
- `SQL_SERVER_PORT=14330` for the SSH tunnel, otherwise `1433`.
- `SQL_DATABASE=ColdChainDemo`.
- `SQL_AGENT_USER=USR_FDE_RO` and `SQL_AGENT_PASSWORD`.
- `LLM_PROVIDER=OLLAMA`, `OPENAI`, or `BEDROCK`.

Recommended choices for the learning exercise:

- `OLLAMA`: local inference on the AI machine; install Ollama and pull the selected model first.
- `BEDROCK`: AWS-managed inference with an EC2 IAM role that permits the required Bedrock model invocation. Set `BEDROCK_MODEL_ID` and `AWS_REGION`.
- `OPENAI`: external API; this is not an AWS-contained inference path.

For Ollama:

```bash
ollama pull qwen2.5:3b
```

Run the tool module and then the orchestrator:

```bash
python -m src.agent_tools
python -m src.orchestrator
```

Try the two requested test questions:

**Question 1 - Domino Effect**

```text
Find any active shipments near Los Angeles (Latitude ~33.8, Longitude ~-118.1). Check the local weather there, and tell me if the current cargo temperature violates the SOP for fresh perishables.
```

**Question 2 - Restraint / no-tool routing**

```text
I'm a new dispatcher on the night shift. Can you quickly explain the difference between a Tier 1 and Tier 2 escalation?
```

The first should retrieve telemetry, then current weather for a returned coordinate, and retrieve the relevant SOP. The second is a general conceptual question and should be answerable without querying the database/weather. Because this question asks for a general explanation rather than the exact official clause, the prompt allows no-tool routing; for an exact company-specific clause, the RAG tool should be used.

Important data caveats:

- The dataset is static/historical. A row is not evidence that a truck is active right now.
- Open-Meteo returns current weather, not historical weather at the original telemetry timestamp.
- If the dataset has no current telemetry, the assistant must say that rather than label old rows as live.

## Phase 4 - add an audit trail

Run `scripts/create_audit_table.sql` as SQL administrator in `ColdChainDemo`.

This creates `FDE_VIEWS.AgentAuditLog`. It grants `USR_FDE_RO` the narrow INSERT exception needed for audit writing and denies SELECT/UPDATE/DELETE on the audit table.

Therefore, the account is **read-only for operational data, with a specific audit-only INSERT permission**. It is not literally read-only across the whole database after this phase.

The demo log records a session ID, node/tool name, timestamp, and limited content. Do not log passwords, API keys, full personal data, or unredacted sensitive operational payloads.

## Phase 5 - run the Streamlit console

```bash
streamlit run src/ui.py
```

Open `http://127.0.0.1:8501` locally. If the app runs on EC2, do not open port 8501 to the whole internet. Use an SSH tunnel for the lab:

```bash
ssh -i path/to/key.pem -N -L 8501:127.0.0.1:8501 ubuntu@AI_EC2_PUBLIC_IP
```

Then open `http://127.0.0.1:8501` on your laptop.

## Phase 6 - deploy the AI application on a separate EC2

Keep SQL Server on the database EC2. Deploy Streamlit/LangGraph on a separate AI EC2 in the same VPC. A small memory-constrained SQL EC2 should not also host a local embedding model and LLM.

1. Create the AI EC2 with private network access to SQL EC2. If using local BGE-M3 embeddings and Ollama, choose memory based on the model sizes; 8 GiB is a practical learning starting point for a small quantized model, while more may be needed.
2. Install Python, Git and ODBC Driver 18:

```bash
sudo apt update
sudo apt install -y python3-pip python3-venv git
bash deployment/install_odbc18_ubuntu.sh
```

3. Copy/clone this project to `/home/ubuntu/cold-chain-fde-learning-lab`.
4. Create the environment and install dependencies:

```bash
cd /home/ubuntu/cold-chain-fde-learning-lab
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
nano .env
```

5. Set `SQL_SERVER_HOST` to the DB EC2 private IP and `SQL_SERVER_PORT=1433`. Allow inbound TCP 1433 on the DB security group from the AI EC2 security group only.
6. Configure Pinecone and the selected LLM provider. Attach an IAM role for Bedrock if using `LLM_PROVIDER=BEDROCK`; avoid long-lived AWS keys on the server.
7. Install/start the service:

```bash
sudo cp deployment/streamlit.service /etc/systemd/system/cold-chain-fde.service
sudo systemctl daemon-reload
sudo systemctl enable --now cold-chain-fde
sudo systemctl status cold-chain-fde
journalctl -u cold-chain-fde -f
```

For an internet-facing deployment, put Streamlit behind HTTPS, authentication, and an Application Load Balancer/WAF or a suitable reverse proxy. The sample service alone is not production security.

## Learning milestones / acceptance checks

| Phase | Pass condition |
|---|---|
| 0 | SQL Server starts; expected CSV fields are present; raw row count matches source row count |
| 1 | SOP PDF text is extracted and indexed; retrieval returns the correct source/page |
| 2 | Agent can SELECT the FDE view; raw table query is denied |
| 3 | Domino question uses relevant tools; general question does not call unnecessary tools |
| 4 | Agent can append an audit row but cannot modify operational tables |
| 5 | Streamlit sends questions and displays grounded responses |
| 6 | AI app runs as a systemd service and reaches SQL only over private VPC connectivity |

## Known POC limitations

- Streamlit has no enterprise SSO/RBAC in this starter kit.
- `MemorySaver` is process-local and volatile; restarting the app loses conversation checkpoints. Use a durable shared LangGraph checkpointer for multi-instance/production use.
- Pinecone and Open-Meteo are external services; evaluate data residency, contracts and outbound access before sending sensitive data.
- The SQL parser allowlists one view and one SELECT statement, but a database read-only principal, statement timeout, least privilege, network controls, and load testing remain mandatory. Do not treat the parser as the only security boundary.
- Current weather does not reconstruct historical weather conditions.
- The dummy SOP thresholds are fictional and need to be replaced by approved operational rules.

## Source references

The mapping and overall tutorial layout were cross-checked against the public project repository:

- https://github.com/nimowhyca/cold-chain-logistics-FDE-Project
- https://raw.githubusercontent.com/nimowhyca/cold-chain-logistics-FDE-Project/main/scripts/ingest_legacy_data.py
- https://raw.githubusercontent.com/nimowhyca/cold-chain-logistics-FDE-Project/main/scripts/setup_security_and_view.sql
- https://raw.githubusercontent.com/nimowhyca/cold-chain-logistics-FDE-Project/main/src/agent_tools.py
- https://raw.githubusercontent.com/nimowhyca/cold-chain-logistics-FDE-Project/main/src/orchestrator.py

The starter kit deliberately strengthens several points for the learning exercise: the SQL parser does not use a simple `startswith('SELECT')` check, the raw file is not bundled, database data is kept out of `master`, passwords are placeholders, and general questions are not forced to call every tool.
# chain-flow-lab
