# commissions.py — разрешение тарифа и расчёт комиссий

from utils import DEFAULT_COMM_OPTIONS_PCT, DEFAULT_COMM_OPTIONS_MIN

def resolve_commission(tariff_name: str, book: dict, default_pct: float, default_min: float) -> tuple[float, float, str, bool]:
    if not tariff_name:
        return default_pct, default_min, "", False
    if tariff_name in book:
        rec = book[tariff_name]
        return rec["pct"], rec["min"], tariff_name, True
    key = tariff_name.lower()
    for name, rec in book.items():
        if name.lower() == key:
            return rec["pct"], rec["min"], name, True
    return default_pct, default_min, tariff_name, False

def calc_option_commission(premium: float, pct: float, min_comm: float) -> float:
    if premium is None or premium <= 0:
        return 0.0
    return max(premium * pct / 100.0, min_comm)
