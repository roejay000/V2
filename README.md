# MNQ Order-Flow Paper Trading Bot

Paper-trading and backtesting project based on Chris Creamer's Robbins World Cup MNQ order-flow strategy (NY open session window, 5m volume filter, Fibonacci retracement discount/invalidation, delta/absorption confirmation, and risk/kill-switch rules).

## Repository Structure

- `bot/` — Core strategy rules, `$10,000` paper wallet engine, backtester, and runner script
- `supabase/migrations/001_paper_bot.sql` — PostgreSQL schema for `bot_state`, `paper_trades`, and `backtest_runs`
- `.github/workflows/paper_bot.yml` — Scheduled GitHub Actions workflow for background checks
- `web/index.html` — Lightweight dashboard connected to Supabase

## Quick Start

1. Create a virtual environment and install dependencies:
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # On Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   ```
2. Copy `.env.example` to `.env` and fill in your Supabase and market-data keys.
3. Run the sample backtest locally:
   ```bash
   python -m bot.backtest_runs
   ```
4. Run the paper bot check:
   ```bash
   python -m bot.run_live_paper
   ```
