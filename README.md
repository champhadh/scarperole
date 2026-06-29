# ScrapeRole

Live job board scanner that finds entry-level roles and sends new listings to Telegram.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp config.example.yaml config.yaml
```

Edit `config.yaml` with your Telegram bot token and chat ID.

## Run

```bash
source .venv/bin/activate
python run_job_assistant.py
```

Single scan:

```bash
python run_job_assistant.py --once
```

## Sources

- hiring.cafe
- Arbeitnow
- LinkedIn (guest API)
