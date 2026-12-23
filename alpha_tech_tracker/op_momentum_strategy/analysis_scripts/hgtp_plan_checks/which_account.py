"""Which account does an engine started on this machine WITHOUT --live reach? Real parser, config and builder; the broker
clients are replaced by stubs, so nothing connects."""
import sys
from unittest import mock
sys.path.insert(0, "/Users/victorhuang/work/alpha_tech_tracker")
from alpha_tech_tracker.op_momentum_strategy import config
from alpha_tech_tracker.op_momentum_strategy.cli.args import parse_args
from alpha_tech_tracker.op_momentum_strategy.cli.windows import _resolve_is_paper
import alpha_tech_tracker.trade_api.tradestation.client as ts
import alpha_tech_tracker.trade_api.alpaca_client.client as al
config._load_config()
class Stub:
    made = None
    def __init__(self, **kw): Stub.made = {k: v for k, v in kw.items() if k in ("environment", "is_paper_trading")}; Stub.keys = kw.get("api_key")
    def restore_session(self, *a): pass
    def verify_session(self): return True
    def authorize_session(self): pass
for argv in (["run"], ["run", "--strategy", "wave-setups"], ["run", "--execution-broker", "tradestation"], ["run", "--execution-broker", "alpaca"]):
    a = parse_args(argv)
    with mock.patch.object(ts, "TradeStationAPIClient", type("TradeStation", (Stub,), {})), mock.patch.object(al, "AlpacaAPIClient", type("Alpaca", (Stub,), {})):
        c = config.build_execution_client(is_paper=_resolve_is_paper(a), broker=a.execution_broker)
    print(f"{' '.join(argv):42s} --live given: {a.live} | execution_broker arg: {a.execution_broker} -> {type(c).__name__} {Stub.made}")
print("config default broker:", config.EXECUTION_BROKER, "| help text of --live:", "Use live trading account (default: paper trading)")
