create table if not exists public.bot_state (
  id text primary key default 'mnq_v1_paper',
  wallet_balance numeric(14, 2) not null default 10000.00,
  starting_balance numeric(14, 2) not null default 10000.00,
  total_trades integer not null default 0,
  wins integer not null default 0,
  losses integer not null default 0,
  consecutive_losses integer not null default 0,
  daily_pnl numeric(14, 2) not null default 0.00,
  trading_date date,
  is_halted boolean not null default false,
  halt_reason text,
  updated_at timestamptz not null default timezone('utc', now())
);

insert into public.bot_state (id)
values ('mnq_v1_paper')
on conflict (id) do nothing;

create table if not exists public.paper_trades (
  id uuid primary key default gen_random_uuid(),
  bot_id text not null references public.bot_state(id) on delete cascade,
  symbol text not null default 'MNQ',
  side text not null check (side in ('LONG', 'SHORT')),
  contracts integer not null check (contracts > 0),
  entry_time timestamptz not null,
  exit_time timestamptz,
  entry_price numeric(12, 2) not null,
  exit_price numeric(12, 2),
  stop_loss numeric(12, 2) not null,
  take_profit numeric(12, 2) not null,
  status text not null default 'OPEN' check (status in ('OPEN', 'WIN', 'LOSS', 'BREAKEVEN', 'CANCELLED')),
  gross_pnl numeric(12, 2) default 0.00,
  fees numeric(12, 2) default 0.00,
  net_pnl numeric(12, 2) default 0.00,
  win_added numeric(12, 2) not null default 0.00,
  loss_subtracted numeric(12, 2) not null default 0.00,
  wallet_before numeric(14, 2) not null,
  wallet_after numeric(14, 2) not null,
  context_json jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default timezone('utc', now())
);

create table if not exists public.backtest_runs (
  id uuid primary key default gen_random_uuid(),
  run_name text not null,
  symbol text not null default 'MNQ',
  timeframe text not null default '5m',
  start_balance numeric(14, 2) not null default 10000.00,
  ending_balance numeric(14, 2) not null,
  total_trades integer not null,
  wins integer not null,
  losses integer not null,
  win_rate_pct numeric(6, 2) not null,
  profit_factor numeric(8, 3),
  max_drawdown_usd numeric(12, 2) not null,
  max_drawdown_pct numeric(6, 2) not null,
  params_json jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default timezone('utc', now())
);

create index if not exists idx_paper_trades_bot_time on public.paper_trades(bot_id, entry_time desc);
create index if not exists idx_backtest_runs_created on public.backtest_runs(created_at desc);
