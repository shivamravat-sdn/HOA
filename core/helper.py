import re


def normalize_location(location):
    # Normalize casing and extra whitespace
    location = location.strip()

    # Common replacements for U.S. city names
    replacements = {
    r"\bSaint\b": "St.",
    r"\bSainte\b": "Ste.",
    r"\bSte\b": "Ste.",
    r"\bMount\b": "Mt.",
    r"\bMt\b": "Mt.",
    r"\bFt\.?\b": "Fort",
    r"\bFort\b": "Fort",  # Normalize to full form
    r"\bEast\b": "E.",
    r"\bWest\b": "W.",
    r"\bNorth\b": "N.",
    r"\bSouth\b": "S.",
    r"\bNortheast\b": "NE",
    r"\bNorthwest\b": "NW",
    r"\bSoutheast\b": "SE",
    r"\bSouthwest\b": "SW",
    r"\bIntl\b": "International",
    r"\bIntl\.\b": "International",
    r"\bInternational\b": "International",
    r"\bCtr\b": "Center",
    r"\bCntr\b": "Center",
    r"\bCentre\b": "Center",
    r"\bHeights\b": "Hts.",
    r"\bParkway\b": "Pkwy.",
    r"\bRoad\b": "Rd.",
    r"\bAvenue\b": "Ave.",
    r"\bBoulevard\b": "Blvd.",
    r"\bDrive\b": "Dr.",
    r"\bPlace\b": "Pl.",
    r"\bLane\b": "Ln.",
    r"\bTerrace\b": "Ter.",
    r"\bCourt\b": "Ct.",
    r"\bSquare\b": "Sq.",
    r"\bHighway\b": "Hwy.",
    r"\bExpressway\b": "Expy.",
}
    for pattern, replacement in replacements.items():
        location = re.sub(pattern, replacement, location, flags=re.IGNORECASE)
    return location