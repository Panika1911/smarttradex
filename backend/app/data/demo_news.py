"""Builds the bundled DEMO headline set (data/news_demo.json).

These are illustrative template headlines for offline demonstration of the sentiment engine.
They are labelled DEMO everywhere in the UI and are not real news.
"""
import json
import random

from ..core.config import get_settings
from .universe import STOCKS

TEMPLATES = [
    "{name} shares rally as quarterly profit beats estimates",
    "{name} wins large order, brokerages upgrade outlook",
    "{name} reports record revenue growth for the quarter",
    "{name} announces dividend and expands capacity",
    "{name} stock trades flat ahead of board meeting",
    "{name} management to address investors at annual meeting",
    "{name} shares unchanged as market awaits inflation data",
    "{name} shares slump after quarterly results miss estimates",
    "{name} downgraded by brokerage on weak demand outlook",
    "{name} faces regulatory probe, stock declines",
]
SECTOR_TEMPLATES = [
    ("Banking", "Banking stocks surge as credit growth stays strong"),
    ("IT", "IT stocks decline on weak global technology spending"),
    ("Energy", "Energy shares rally as crude prices stabilise"),
    ("FMCG", "FMCG companies report steady rural demand"),
    ("Automobile", "Auto sales growth slows; analysts remain cautious"),
]


def write_news(seed: int = 7) -> int:
    rng = random.Random(seed)
    items = []
    for s in STOCKS:
        for t in rng.sample(TEMPLATES, 3):
            items.append({"title": t.format(name=s["name"].replace(" Ltd", "")), "source": "SmartTradeX Demo Feed",
                          "symbol": s["symbol"], "sector": s["sector"]})
    for sector, t in SECTOR_TEMPLATES:
        items.append({"title": t, "source": "SmartTradeX Demo Feed", "symbol": "", "sector": sector})
    rng.shuffle(items)
    path = get_settings().DATA_DIR / "news_demo.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(items, indent=1))
    return len(items)
