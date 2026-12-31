"""EOD digest → human-readable text. Single renderer shared by the API's
?format=text mode so the Inbox shows the same content notifications describe."""
from __future__ import annotations

import re


def _worded(reason: str) -> str:
    """One of the record's reasons with the market's code as its word:
    "regime RISK_OFF, target reached" reads "market mood Cautious, target reached"."""
    from core.delivery.brief import regime_word
    return re.sub(r"\b(?:market )?regime ([A-Z][A-Z_]+)\b",
                  lambda m: f"market mood {regime_word(m.group(1))}", str(reason))


def render_digest_text(digest: dict) -> str:
    lines = [f"EOD digest — {digest.get('date', '')}"]
    pv = digest.get("portfolio_value")
    pnl = digest.get("total_pnl_pct")
    if pv is not None:
        # FIX-088: a digest without `basis` counted the open holdings only.
        whole = digest.get("basis") == "equity"
        row = f"{'Portfolio value' if whole else 'Open holdings'}: ₹{pv:,.0f}"
        if pnl is not None:
            row += f" ({pnl:+.1f}% {'total P&L' if whole else 'on their cost'})"
        lines.append(row)
    if (digest.get("loss_limit") or {}).get("text"):     # PR-028
        lines.append(digest["loss_limit"]["text"])
    for h in digest.get("holdings", []):
        row = f"{h.get('verdict', '?')}: {h.get('symbol', '?')}"
        why = (h.get("plain") or {}).get("why")
        if why:                          # PR-007: it says why no shares or no review
            row += f" — {why}"
        else:
            if h.get("reason"):
                row += f" — {h['reason']}"
            if h.get("top_up_skipped"):
                row += f" ({h['top_up_skipped']})"
            if h.get("not_reviewed"):
                row += f" ({h['not_reviewed']})"
        lines.append(row)
    esc = digest.get("escalations") or []
    if esc:
        lines.append("Escalations: " + ", ".join(esc))
    dep = digest.get("deployment")
    review = digest.get("plain_review")
    if dep and review:
        lines.append(f"New buys: {review['did']} {review['why']} {review['next']}")
    elif dep and dep.get("error"):
        lines.append(f"Idle cash: nothing bought; {dep['error']}")
    elif dep:
        # SA-049: what idle cash bought, and why any of it stayed idle.
        from core.delivery.brief import regime_word
        from core.portfolio.explain import day_buys, top_up_words
        bought = ", ".join(dep.get("bought") or []) or "nothing"
        switched, top_ups = day_buys(digest.get("trades"))      # FIX-097
        also = ((f"; a switch bought {', '.join(switched)}" if switched else "")
                + (f"; topped up {top_up_words(top_ups)}" if top_ups else ""))
        mood = f"market mood {regime_word(dep['regime'])}" if dep.get("regime") else "no market mood"
        lines.append(f"Idle cash: bought {bought}{also}; invested "
                     f"{dep.get('invested_before_pct', 0):.1f}% → "
                     f"{dep.get('invested_after_pct', 0):.1f}% against a target of "
                     f"{dep.get('target_pct', 0):.1f}% ({mood}). "
                     + "; ".join(_worded(r) for r in dep.get("reasons") or []))
    return "\n".join(lines)
