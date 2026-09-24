# websites domain
import os

DATASET = os.environ["DATASET"]
if DATASET not in ["webarena", "visualwebarena"]:
    raise ValueError("Please set the DATASET environment variable, the possible options are `webarena`, `visualwebarena` and `miniwob++`")

# WebArena
if DATASET == "webarena":
    REDDIT = os.environ.get("REDDIT", "")
    SHOPPING = os.environ.get("SHOPPING", "")
    SHOPPING_ADMIN = os.environ.get("SHOPPING_ADMIN", "")
    GITLAB = os.environ.get("GITLAB", "")
    WIKIPEDIA = os.environ.get("WIKIPEDIA", "")
    MAP = os.environ.get("MAP", "")
    HOMEPAGE = os.environ.get("HOMEPAGE", "")
    assert (
        REDDIT
        and SHOPPING
        and SHOPPING_ADMIN
        and GITLAB
        and WIKIPEDIA
        and MAP
        and HOMEPAGE
    ), (
        f"Please setup the URLs to each site. Current: \n"
        + f"Reddit: {REDDIT}\n"
        + f"Shopping: {SHOPPING}\n"
        + f"Shopping Admin: {SHOPPING_ADMIN}\n"
        + f"Gitlab: {GITLAB}\n"
        + f"Wikipedia: {WIKIPEDIA}\n"
        + f"Map: {MAP}\n"
        + f"Homepage: {HOMEPAGE}\n"
    )
    
    URL_MAPPINGS = {
        REDDIT: "http://reddit.com",
        SHOPPING: "http://onestopmarket.com",
        SHOPPING_ADMIN: "http://luma.com/admin",
        GITLAB: "http://gitlab.com",
        WIKIPEDIA: "http://wikipedia.org",
        MAP: "http://openstreetmap.org",
        HOMEPAGE: "http://homepage.com",
    }
    
elif DATASET == "visualwebarena":
    REDDIT = os.environ.get("REDDIT", "")
    SHOPPING = os.environ.get("SHOPPING", "")
    GITLAB = os.environ.get("GITLAB", "")  # Add GITLAB
    WIKIPEDIA = os.environ.get("WIKIPEDIA", "")
    HOMEPAGE = os.environ.get("HOMEPAGE", "")
    CLASSIFIEDS = os.environ.get("CLASSIFIEDS", "")
    CLASSIFIEDS_RESET_TOKEN = os.environ.get("CLASSIFIEDS_RESET_TOKEN", "")
    REDDIT_RESET_URL = os.environ.get("REDDIT_RESET_URL", "")

    assert (
        REDDIT
        and SHOPPING
        and GITLAB  # Add GITLAB check
        and WIKIPEDIA
        and HOMEPAGE
        and CLASSIFIEDS
        and CLASSIFIEDS_RESET_TOKEN
    ), (
        f"Please setup the URLs and tokens to each site. Current: "
        + f"Reddit: {REDDIT}\n"  # Add newline to keep format consistent
        + f"Shopping: {SHOPPING}\n"
        + f"Gitlab: {GITLAB}\n"  # Add GITLAB hint
        + f"Wikipedia: {WIKIPEDIA}\n"
        + f"Homepage: {HOMEPAGE}\n"
        + f"Classifieds: {CLASSIFIEDS}\n"
        + f"Classifieds reset token: {CLASSIFIEDS_RESET_TOKEN}\n"
    )
    
    URL_MAPPINGS = {
        REDDIT: "http://reddit.com",
        SHOPPING: "http://onestopmarket.com",
        GITLAB: "http://gitlab.com",  # Add GITLAB mapping
        WIKIPEDIA: "http://wikipedia.org",
        HOMEPAGE: "http://homepage.com",
        CLASSIFIEDS: "http://classifieds.com",
    }
    
else:
    raise ValueError(f"Dataset not implemented: {DATASET}")


ACCOUNTS = {
    "reddit": {"username": "MarvelsGrantMan136", "password": "test1234"},
    "shopping": {
        "username": "emma.lopez@gmail.com",
        "password": "Password.123",
    },
    "classifieds": {
        "username": "blake.sullivan@gmail.com",
        "password": "Password.123",
    },
    "shopping_site_admin": {"username": "admin", "password": "admin1234"},
    "shopping_admin": {"username": "admin", "password": "admin1234"},
    "gitlab": {"username": "byteblaze", "password": "hello1234"},
}

# Added at end of env_config.py

from urllib.parse import urlparse, urlunparse

def set_site_port(site_name, port):
    """Dynamically set the port for the specified site"""
    global REDDIT, SHOPPING, SHOPPING_ADMIN, GITLAB, WIKIPEDIA, MAP, HOMEPAGE, CLASSIFIEDS
    
    # Select the variable to modify based on site_name
    site_map = {
        'reddit': 'REDDIT',
        'shopping': 'SHOPPING',
        'shopping_admin': 'SHOPPING_ADMIN',
        'gitlab': 'GITLAB',
        'wikipedia': 'WIKIPEDIA',
        'map': 'MAP',
        'homepage': 'HOMEPAGE',
        'classifieds': 'CLASSIFIEDS',
    }
    
    if site_name.lower() not in site_map:
        raise ValueError(f"Unknown site: {site_name}")
    
    var_name = site_map[site_name.lower()]
    current_url = globals()[var_name]
    
    parsed = urlparse(current_url)
    new_hostname = parsed.hostname
    new_netloc = f"{new_hostname}:{port}" if port else new_hostname
    new_url = urlunparse((
        parsed.scheme,
        new_netloc,
        parsed.path,
        parsed.params,
        parsed.query,
        parsed.fragment
    ))
    
    # Update global variable
    globals()[var_name] = new_url
    
    # Update URL_MAPPINGS
    if current_url in URL_MAPPINGS:
        URL_MAPPINGS[new_url] = URL_MAPPINGS.pop(current_url)
    
    print(f"✓ Updated {var_name}: {current_url} -> {new_url}")
    return new_url
