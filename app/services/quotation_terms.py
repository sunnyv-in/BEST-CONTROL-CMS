"""Standard quotation terms, captured in the commercial payload at issue."""
MARKET_PRICE_NOTICE = (
    "Prices are based on prevailing market rates on the quotation date. "
    "Changes in raw material costs, taxes, freight or other market conditions "
    "may affect future pricing. Please request a revised quotation after the "
    "validity period or before confirming a delayed order. "
    "Any change to an accepted order requires mutual agreement."
)

def price_notice(payload, status):
    if status == "draft":
        return payload.get("market_price_notice") or MARKET_PRICE_NOTICE
    return payload.get("market_price_notice", "")
