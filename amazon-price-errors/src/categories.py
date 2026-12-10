"""Autopilot: Amazon search aliases (the `i=` parameter) per category and marketplace.
Lets users scan whole departments for discounts without thinking of keywords."""

EU = {"electronics": "electronics", "videogames": "videogames", "toys": "toys", "home": "kitchen",
      "tools": "diy", "sports": "sports", "beauty": "beauty", "computers": "computers", "baby": "baby",
      "fashion": "fashion"}
UK = {**EU, "toys": "kids"}
AMERICAS = {"electronics": "electronics", "videogames": "videogames", "toys": "toys-and-games", "home": "garden",
            "tools": "tools", "sports": "sporting", "beauty": "beauty", "computers": "computers",
            "baby": "baby-products", "fashion": "fashion"}

ALIASES = {**{c: EU for c in ["es", "de", "it", "fr", "nl", "be", "ie", "pl", "se"]},
           "uk": UK, **{c: AMERICAS for c in ["us", "ca", "mx", "br", "in", "au", "jp"]}}

LABELS = {"electronics": "Electronics", "videogames": "Video games", "toys": "Toys & LEGO", "home": "Home & kitchen",
          "tools": "Tools & DIY", "sports": "Sports", "beauty": "Beauty", "computers": "Computers",
          "baby": "Baby", "fashion": "Fashion"}


def category_url(country: str, domain: str, category: str, min_discount: int) -> str | None:
    alias = ALIASES.get(country, EU).get(category)
    if not alias:
        return None
    return f"https://www.{domain}/s?i={alias}&rh=p_8%3A{int(min_discount)}-99"
