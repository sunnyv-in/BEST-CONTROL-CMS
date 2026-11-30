"""Standard quotation terms, captured in the commercial payload at issue."""
MARKET_PRICE_NOTICE = (
    "Prices reflect prevailing market rates on the quotation date and may vary "
    "with costs, taxes, freight, quantities or specifications. Obtain a revised "
    "quotation after expiry or before delayed order placement. "
    "Accepted orders may be revised only by mutual agreement."
)

def price_notice(payload, status):
    if status == "draft":
        return MARKET_PRICE_NOTICE
    return payload.get("market_price_notice", "")
