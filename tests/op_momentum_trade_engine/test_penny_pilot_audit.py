from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest

from alpha_tech_tracker.op_momentum_strategy import penny_pilot_audit as audit

REASON = "Price = 5.07 not rounded to a valid price increment [ 0.1 ]"


@pytest.mark.parametrize("when_sent", [True, False])
def test_the_tick_is_read_from_a_refusal_and_from_a_rejection(when_sent):
    client = MagicMock()
    client.get_stock_quote.return_value = {"QuoteResponse": {"QuoteData": [{"All": {"bid": 99.0, "ask": 101.0}}]}}
    client.get_option_quote_by_occ.return_value = {"mid": 5.2}
    if when_sent:
        client.place_option_order.side_effect = RuntimeError(REASON)
    client.order_status.return_value = {"status": "canceled", "reject_reason": REASON}
    with patch.object(audit, "_select_itm_call", return_value={"occ_symbol": "RH260116C00100000"}):
        result = audit.probe_ticker(client, "RH")
        assert (result["tick"], result["classification"], result["error"]) == (Decimal("0.1"), "non_pilot", None)
        client.place_option_order.side_effect = RuntimeError("Not enough buying power")
        assert "buying power" in audit.probe_ticker(client, "RH")["error"]
