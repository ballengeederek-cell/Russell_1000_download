"""Sector and industry ETF universe used by the RRG platform.

Edit these dictionaries to add or remove ETFs. Tickers that Yahoo Finance
cannot return data for are skipped automatically.
"""

BENCHMARK = "SPY"

# Select Sector SPDR ETFs (the 11 GICS sectors)
SECTORS = {
    "XLK": "Technology",
    "XLV": "Health Care",
    "XLF": "Financials",
    "XLY": "Consumer Discretionary",
    "XLC": "Communication Services",
    "XLI": "Industrials",
    "XLP": "Consumer Staples",
    "XLE": "Energy",
    "XLB": "Materials",
    "XLU": "Utilities",
    "XLRE": "Real Estate",
}

# Major industry / sub-industry ETFs for each sector
INDUSTRIES = {
    "XLK": {
        "SMH": "Semiconductors (VanEck)",
        "SOXX": "Semiconductors (iShares)",
        "IGV": "Software",
        "CIBR": "Cybersecurity",
        "SKYY": "Cloud Computing",
        "XSW": "Software & Services",
    },
    "XLV": {
        "IBB": "Biotechnology",
        "XBI": "Biotech (equal weight)",
        "XPH": "Pharmaceuticals",
        "IHI": "Medical Devices",
        "IHF": "Health Care Providers",
        "XHS": "Health Care Services",
    },
    "XLF": {
        "KBE": "Banks",
        "KRE": "Regional Banks",
        "IAI": "Broker-Dealers & Exchanges",
        "KIE": "Insurance",
        "KCE": "Capital Markets",
        "IPAY": "Payments / Fintech",
    },
    "XLY": {
        "XRT": "Retail",
        "ITB": "Home Construction",
        "XHB": "Homebuilders & Building",
        "CARZ": "Autos",
        "PEJ": "Leisure & Entertainment",
        "IBUY": "Online Retail",
    },
    "XLC": {
        "FDN": "Internet",
        "SOCL": "Social Media",
        "IYZ": "Telecommunications",
        "XTL": "Telecom (equal weight)",
        "ESPO": "Video Games & Esports",
    },
    "XLI": {
        "ITA": "Aerospace & Defense",
        "XAR": "Aerospace & Defense (eq wt)",
        "IYT": "Transportation",
        "JETS": "Airlines",
        "PAVE": "Infrastructure",
        "PKB": "Building & Construction",
    },
    "XLP": {
        "PBJ": "Food & Beverage",
        "IYK": "Consumer Goods",
        "KXI": "Global Consumer Staples",
        "MOO": "Agribusiness",
    },
    "XLE": {
        "XOP": "Oil & Gas E&P",
        "OIH": "Oil Services",
        "XES": "Oil & Gas Equipment",
        "AMLP": "MLPs / Midstream",
        "CRAK": "Oil Refiners",
        "FCG": "Natural Gas",
    },
    "XLB": {
        "XME": "Metals & Mining",
        "GDX": "Gold Miners",
        "COPX": "Copper Miners",
        "SLX": "Steel",
        "LIT": "Lithium & Battery",
        "WOOD": "Timber & Forestry",
    },
    "XLU": {
        "ICLN": "Clean Energy",
        "TAN": "Solar",
        "PHO": "Water",
        "NLR": "Nuclear",
        "URA": "Uranium",
    },
    "XLRE": {
        "REZ": "Residential REITs",
        "INDS": "Industrial REITs",
        "SRVR": "Data Center & Infrastructure REITs",
        "MORT": "Mortgage REITs",
        "KBWY": "High-Yield REITs",
    },
}


def all_tickers():
    tickers = {BENCHMARK, *SECTORS}
    for group in INDUSTRIES.values():
        tickers.update(group)
    return sorted(tickers)


def label(ticker):
    if ticker == BENCHMARK:
        return "S&P 500"
    if ticker in SECTORS:
        return SECTORS[ticker]
    for group in INDUSTRIES.values():
        if ticker in group:
            return group[ticker]
    return ticker
