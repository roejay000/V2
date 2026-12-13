from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


MNQ_POINT_VALUE = 2.00  # $2.00 per point for Micro E-mini Nasdaq-100


@dataclass
class TradeRecord:
    trade_id: int
    side: str  # "LONG" or "SHORT"
    contracts: int
    entry_price: float
    exit_price: float
    stop_loss: float
    take_profit: float
    fees: float
    gross_pnl: float
    net_pnl: float
    win_added: float
    loss_subtracted: float
    wallet_before: float
    wallet_after: float
    outcome: str  # "WIN" or "LOSS"
    meta: Dict[str, Any] = field(default_factory=dict)


@dataclass
class PaperWalletEngine:
    starting_balance: float = 10000.00
    risk_per_trade_pct: float = 0.01  # 1% = $100 at $10k
    fee_per_contract_rt: float = 1.24  # round-trip commission + exchange estimate
    max_consecutive_losses: int = 2
    daily_max_loss_usd: float = 200.00
    min_5m_volume: int = 20000

    wallet_balance: float = field(init=False)
    peak_balance: float = field(init=False)
    max_drawdown_usd: float = field(init=False, default=0.0)
    max_drawdown_pct: float = field(init=False, default=0.0)
    consecutive_losses: int = field(init=False, default=0)
    daily_pnl: float = field(init=False, default=0.0)
    trades: List[TradeRecord] = field(init=False, default_factory=list)

    def __post_init__(self) -> None:
        self.wallet_balance = float(self.starting_balance)
        self.peak_balance = float(self.starting_balance)

    def reset_day(self) -> None:
        self.daily_pnl = 0.0
        self.consecutive_losses = 0

    def can_trade(self, bar_volume_5m: int) -> tuple[bool, str]:
        if bar_volume_5m < self.min_5m_volume:
            return False, f"Volume {bar_volume_5m} < {self.min_5m_volume}"
        if self.consecutive_losses >= self.max_consecutive_losses:
            return False, f"Max consecutive losses ({self.max_consecutive_losses}) reached"
        if self.daily_pnl <= -abs(self.daily_max_loss_usd):
            return False, f"Daily loss limit (-${abs(self.daily_max_loss_usd):.2f}) reached"
        return True, "OK"

    def calculate_contracts(self, entry_price: float, stop_loss: float) -> int:
        stop_points = abs(entry_price - stop_loss)
        if stop_points <= 0:
            return 0
        risk_budget = self.wallet_balance * self.risk_per_trade_pct
        raw_contracts = int(risk_budget // (stop_points * MNQ_POINT_VALUE))
        return max(1, raw_contracts)

    def record_trade(
        self,
        side: str,
        entry_price: float,
        exit_price: float,
        stop_loss: float,
        take_profit: float,
        contracts: Optional[int] = None,
        meta: Optional[Dict[str, Any]] = None,
    ) -> TradeRecord:
        side_u = side.upper()
        qty = contracts if contracts is not None else self.calculate_contracts(entry_price, stop_loss)
        if qty < 1:
            raise ValueError("Invalid contract quantity (< 1)")

        direction = 1.0 if side_u == "LONG" else -1.0
        gross_pnl = (exit_price - entry_price) * direction * MNQ_POINT_VALUE * qty
        fees = self.fee_per_contract_rt * qty
        net_pnl = gross_pnl - fees

        wallet_before = self.wallet_balance
        win_added = 0.0
        loss_subtracted = 0.0

        if net_pnl > 0:
            win_added = round(net_pnl, 2)
            loss_subtracted = 0.0
            outcome = "WIN"
            self.consecutive_losses = 0
        else:
            win_added = 0.0
            loss_subtracted = round(abs(net_pnl), 2)
            outcome = "LOSS"
            self.consecutive_losses += 1

        self.wallet_balance = round(wallet_before + net_pnl, 2)
        self.daily_pnl = round(self.daily_pnl + net_pnl, 2)

        if self.wallet_balance > self.peak_balance:
            self.peak_balance = self.wallet_balance

        dd_usd = max(0.0, self.peak_balance - self.wallet_balance)
        dd_pct = (dd_usd / self.peak_balance * 100.0) if self.peak_balance > 0 else 0.0
        if dd_usd > self.max_drawdown_usd:
            self.max_drawdown_usd = round(dd_usd, 2)
        if dd_pct > self.max_drawdown_pct:
            self.max_drawdown_pct = round(dd_pct, 2)

        rec = TradeRecord(
            trade_id=len(self.trades) + 1,
            side=side_u,
            contracts=qty,
            entry_price=entry_price,
            exit_price=exit_price,
            stop_loss=stop_loss,
            take_profit=take_profit,
            fees=round(fees, 2),
            gross_pnl=round(gross_pnl, 2),
            net_pnl=round(net_pnl, 2),
            win_added=win_added,
            loss_subtracted=loss_subtracted,
            wallet_before=round(wallet_before, 2),
            wallet_after=self.wallet_balance,
            outcome=outcome,
            meta=meta or {},
        )
        self.trades.append(rec)
        return rec

    def summary(self) -> Dict[str, Any]:
        total = len(self.trades)
        wins = sum(1 for t in self.trades if t.outcome == "WIN")
        losses = sum(1 for t in self.trades if t.outcome == "LOSS")
        gross_wins = sum(t.net_pnl for t in self.trades if t.net_pnl > 0)
        gross_losses = abs(sum(t.net_pnl for t in self.trades if t.net_pnl < 0))
        profit_factor = round(gross_wins / gross_losses, 3) if gross_losses > 0 else None
        win_rate_pct = round((wins / total) * 100.0, 2) if total > 0 else 0.0

        return {
            "starting_balance": self.starting_balance,
            "current_wallet": self.wallet_balance,
            "total_trades": total,
            "wins": wins,
            "losses": losses,
            "win_rate_pct": win_rate_pct,
            "profit_factor": profit_factor,
            "max_drawdown_usd": self.max_drawdown_usd,
            "max_drawdown_pct": self.max_drawdown_pct,
        }


def check_long_setup_confirmation(
    bars_5m: List[Dict[str, Any]],
    swing_low: float,
    swing_high: float,
    val_price: float,
    min_volume: int = 20000,
) -> Optional[Dict[str, Any]]:
    """Evaluates the last 3 completed 5m bars for a bullish discount pullback."""
    if len(bars_5m) < 3 or swing_high <= swing_low:
        return None

    rng = swing_high - swing_low
    fib_705 = swing_high - 0.705 * rng
    fib_886 = swing_high - 0.886 * rng

    b_abs, b_shift, b_conf = bars_5m[-3], bars_5m[-2], bars_5m[-1]

    if any(b["close"] < fib_886 for b in (b_abs, b_shift, b_conf)):
        return None

    if b_conf["volume"] < min_volume:
        return None

    in_discount = (b_abs["low"] <= fib_705) and (b_abs["close"] <= val_price)
    seller_absorption = in_discount and (b_abs["delta"] < 0)
    bullish_shift = (b_shift["close"] > b_shift["open"]) and (b_shift["delta"] > 0)
    second_fail_and_flip = (
        (b_conf["low"] > b_abs["low"])
        and (b_conf["close"] > b_conf["open"])
        and (b_conf["delta"] > 0)
    )

    if seller_absorption and bullish_shift and second_fail_and_flip:
        entry = float(b_conf["close"])
        stop = float(min(b_abs["low"], b_conf["low"]) - 0.50)
        if entry <= stop:
            return None
        risk_pts = entry - stop
        target = round(entry + 1.5 * risk_pts, 2)
        return {
            "side": "LONG",
            "entry_price": entry,
            "stop_loss": stop,
            "take_profit": target,
            "fib_705": round(fib_705, 2),
            "fib_886": round(fib_886, 2),
        }
    return None


def run_backtest(
    bars_5m: List[Dict[str, Any]],
    swing_low: float,
    swing_high: float,
    val_price: float,
) -> Dict[str, Any]:
    engine = PaperWalletEngine()
    open_trade: Optional[Dict[str, Any]] = None

    for i in range(3, len(bars_5m)):
        bar = bars_5m[i]

        if open_trade is not None:
            if bar["low"] <= open_trade["stop_loss"]:
                engine.record_trade(
                    side="LONG",
                    entry_price=open_trade["entry_price"],
                    exit_price=open_trade["stop_loss"],
                    stop_loss=open_trade["stop_loss"],
                    take_profit=open_trade["take_profit"],
                    contracts=open_trade["contracts"],
                    meta={"exit_reason": "STOP_LOSS"},
                )
                open_trade = None
            elif bar["high"] >= open_trade["take_profit"]:
                engine.record_trade(
                    side="LONG",
                    entry_price=open_trade["entry_price"],
                    exit_price=open_trade["take_profit"],
                    stop_loss=open_trade["stop_loss"],
                    take_profit=open_trade["take_profit"],
                    contracts=open_trade["contracts"],
                    meta={"exit_reason": "TAKE_PROFIT_1.5R"},
                )
                open_trade = None
            continue

        allowed, _ = engine.can_trade(bar["volume"])
        if not allowed:
            continue

        sig = check_long_setup_confirmation(
            bars_5m=bars_5m[: i + 1],
            swing_low=swing_low,
            swing_high=swing_high,
            val_price=val_price,
            min_volume=engine.min_5m_volume,
        )
        if sig is not None:
            qty = engine.calculate_contracts(sig["entry_price"], sig["stop_loss"])
            if qty >= 1:
                open_trade = {**sig, "contracts": qty}

    return engine.summary()


if __name__ == "__main__":
    sample_bars = [
        {"open": 20050.0, "high": 20060.0, "low": 20010.0, "close": 20020.0, "volume": 25000, "delta": -420.0},
        {"open": 20020.0, "high": 20045.0, "low": 20018.0, "close": 20040.0, "volume": 24000, "delta": 310.0},
        {"open": 20040.0, "high": 20055.0, "low": 20015.0, "close": 20050.0, "volume": 26500, "delta": 280.0},
        {"open": 20050.0, "high": 20085.0, "low": 20048.0, "close": 20080.0, "volume": 28000, "delta": 500.0},
    ]
    print(run_backtest(sample_bars, swing_low=20000.0, swing_high=20100.0, val_price=20060.0))
