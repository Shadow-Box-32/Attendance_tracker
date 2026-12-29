def stats(attended, total, target):
    """Attendance figures, using whole numbers to avoid rounding errors."""
    if total == 0:
        return {"percent": None, "safe": 0, "need": 0, "ok": True}
    percent = (attended * 1000 // total) / 10  # rounded down, never flatters
    ok = attended * 100 >= target * total
    safe = attended * 100 // target - total if ok else 0
    if ok:
        need = 0
    elif target == 100:
        need = None  # a missed class makes 100% impossible
    else:
        need = -(-(target * total - 100 * attended) // (100 - target))
    return {"percent": percent, "safe": safe, "need": need, "ok": ok}
