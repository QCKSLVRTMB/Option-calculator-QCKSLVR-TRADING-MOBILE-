# commissions.py — разрешение тарифа и расчёт комиссий для опционов

from utils import DEFAULT_COMM_OPTIONS_PCT, DEFAULT_COMM_OPTIONS_MIN

def resolve_option_commission(tariff_name: str, book: dict) -> tuple[float, float, float, str, bool]:
    """
    Возвращает (pct_buy, min_buy, pct_sell, resolved_name, found).
    """
    if not tariff_name:
        return DEFAULT_COMM_OPTIONS_PCT, DEFAULT_COMM_OPTIONS_MIN, DEFAULT_COMM_OPTIONS_PCT, "", False
    if tariff_name in book:
        rec = book[tariff_name]
        return rec["pct_buy"], rec["min_buy"], rec["pct_sell"], tariff_name, True
    key = tariff_name.lower()
    for name, rec in book.items():
        if name.lower() == key:
            return rec["pct_buy"], rec["min_buy"], rec["pct_sell"], name, True
    return DEFAULT_COMM_OPTIONS_PCT, DEFAULT_COMM_OPTIONS_MIN, DEFAULT_COMM_OPTIONS_PCT, tariff_name, False

def calc_option_commission(premium: float, pct: float, min_comm: float) -> float:
    if premium is None or premium <= 0:
        return 0.0
    return max(premium * pct / 100.0, min_comm)
