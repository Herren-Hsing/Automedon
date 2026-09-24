"""Script to automatically login each website"""
import argparse
import glob
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor
from itertools import combinations
from pathlib import Path

from playwright.sync_api import sync_playwright
from browser_env.env_config import ACCOUNTS

DATASET = os.environ["DATASET"]

# Declare global variables
SITES = []
URLS = []
EXACT_MATCH = []
KEYWORDS = []
GITLAB = ""
REDDIT = ""
SHOPPING = ""
SHOPPING_ADMIN = ""
CLASSIFIEDS = ""

HEADLESS = True
SLOW_MO = 0


def replace_port_in_url(url: str, new_port: int) -> str:
    """Replace port number in URL"""
    # Match http://host:port or https://host:port
    pattern = r'(https?://[^:/]+)(:\d+)?'
    match = re.match(pattern, url)
    if match:
        base = match.group(1)
        rest = url[match.end():]
        return f"{base}:{new_port}{rest}"
    return url


def init_sites_and_urls(site_type: str = None, site_port: int = None):
    """Initialize site list and URLs, replacing ports based on parameters"""
    global SITES, URLS, EXACT_MATCH, KEYWORDS
    global GITLAB, REDDIT, SHOPPING, SHOPPING_ADMIN, CLASSIFIEDS
    
    if DATASET == "webarena":
        from browser_env.env_config import (
            GITLAB as _GITLAB,
            REDDIT as _REDDIT,
            SHOPPING as _SHOPPING,
            SHOPPING_ADMIN as _SHOPPING_ADMIN,
        )
        
        GITLAB = _GITLAB
        REDDIT = _REDDIT
        SHOPPING = _SHOPPING
        SHOPPING_ADMIN = _SHOPPING_ADMIN
        
        # Replace port for the specified site based on parameters
        if site_type and site_port:
            if site_type == "gitlab":
                GITLAB = replace_port_in_url(GITLAB, site_port)
            elif site_type == "reddit":
                REDDIT = replace_port_in_url(REDDIT, site_port)
            elif site_type == "shopping":
                SHOPPING = replace_port_in_url(SHOPPING, site_port)
            elif site_type == "shopping_admin":
                SHOPPING_ADMIN = replace_port_in_url(SHOPPING_ADMIN, site_port)
        
        SITES = ["gitlab", "shopping", "shopping_admin", "reddit"]
        URLS = [
            f"{GITLAB}/-/profile",
            f"{SHOPPING}/wishlist/",
            f"{SHOPPING_ADMIN}/dashboard",
            f"{REDDIT}/user/{ACCOUNTS['reddit']['username']}/account",
        ]
        EXACT_MATCH = [True, True, True, True]
        KEYWORDS = ["", "", "Dashboard", "Delete"]

    elif DATASET == "visualwebarena":
        from browser_env.env_config import (
            CLASSIFIEDS as _CLASSIFIEDS,
            GITLAB as _GITLAB,
            REDDIT as _REDDIT,
            SHOPPING as _SHOPPING,
        )
        
        CLASSIFIEDS = _CLASSIFIEDS
        GITLAB = _GITLAB
        REDDIT = _REDDIT
        SHOPPING = _SHOPPING
        
        # Replace port for the specified site based on parameters
        if site_type and site_port:
            if site_type == "gitlab":
                GITLAB = replace_port_in_url(GITLAB, site_port)
            elif site_type == "reddit":
                REDDIT = replace_port_in_url(REDDIT, site_port)
            elif site_type == "shopping":
                SHOPPING = replace_port_in_url(SHOPPING, site_port)
            elif site_type == "classifieds":
                CLASSIFIEDS = replace_port_in_url(CLASSIFIEDS, site_port)
        
        print("=====", REDDIT)
        SITES = ["gitlab", "shopping", "reddit", "classifieds"]
        URLS = [
            f"{GITLAB}/-/profile",
            f"{SHOPPING}/wishlist/",
            f"{REDDIT}/user/{ACCOUNTS['reddit']['username']}/account",
            f"{CLASSIFIEDS}/index.php?page=user&action=items",
        ]
        EXACT_MATCH = [True, True, True, True]
        KEYWORDS = ["", "", "Delete", "My listings"]
    else:
        raise ValueError(f"Dataset not implemented: {DATASET}")

    assert len(SITES) == len(URLS) == len(EXACT_MATCH) == len(KEYWORDS)


def is_expired(
    storage_state: Path, url: str, keyword: str, url_exact: bool = True
) -> bool:
    """Test whether the cookie is expired"""
    print(f"[CHECK] Checking cookie file: {storage_state}")
    print(f"[CHECK] Target URL: {url}")

    if not storage_state.exists():
        print(f"[CHECK] File does not exist")
        return True

    context_manager = sync_playwright()
    playwright = context_manager.__enter__()
    browser = playwright.chromium.launch(headless=True, slow_mo=SLOW_MO)
    context = browser.new_context(storage_state=storage_state)
    page = context.new_page()
    try:
        page.goto(url, timeout=15000)
    except Exception as e:
        print(f"[CHECK] Unable to connect to {url}: {e}, treating as needing re-login")
        context_manager.__exit__(None, None, None)
        return True
    time.sleep(1)
    d_url = page.url
    content = page.content()
    context_manager.__exit__(None, None, None)
    
    if keyword:
        result = keyword not in content
        print(f"[CHECK] Keyword '{keyword}' {'not found (expired)' if result else 'found (valid)'}")
        return result
    else:
        if url_exact:
            result = d_url != url
            print(f"[CHECK] URL exact match: {'no match (expired)' if result else 'matched (valid)'}")
            print(f"[CHECK] Expected: {url}, Actual: {d_url}")
            return result
        else:
            result = url not in d_url
            print(f"[CHECK] URL partial match: {'no match (expired)' if result else 'matched (valid)'}")
            return result


def renew_comb(comb: list[str], auth_folder: str = "./.auth", port_suffix: str = "") -> None:
    """
    Args:
        comb: list of site combinations
        auth_folder: authentication folder
        port_suffix: port suffix to distinguish the same site on different ports
    """
    global GITLAB, REDDIT, SHOPPING, SHOPPING_ADMIN, CLASSIFIEDS
    
    print(f"\n[LOGIN] Starting login: {comb} (port identifier: {port_suffix or 'default'})")
    
    context_manager = sync_playwright()
    playwright = context_manager.__enter__()
    browser = playwright.chromium.launch(headless=HEADLESS)
    context = browser.new_context()
    page = context.new_page()

    try:
        if "shopping" in comb:
            username = ACCOUNTS["shopping"]["username"]
            password = ACCOUNTS["shopping"]["password"]
            print(f"[LOGIN] Logging in to Shopping...")
            print(f"[LOGIN] URL: {SHOPPING}/customer/account/login/")
            page.goto(f"{SHOPPING}/customer/account/login/", timeout=30000)
            page.get_by_label("Email", exact=True).fill(username)
            page.get_by_label("Password", exact=True).fill(password)
            page.get_by_role("button", name="Sign In").click()

        if "reddit" in comb:
            username = ACCOUNTS["reddit"]["username"]
            password = ACCOUNTS["reddit"]["password"]
            print(f"[LOGIN] Logging in to Reddit...")
            print(f"[LOGIN] URL: {REDDIT}/login")
            page.goto(f"{REDDIT}/login", timeout=30000)
            page.get_by_label("Username").fill(username)
            page.get_by_label("Password").fill(password)
            page.get_by_role("button", name="Log in").click()

        if "classifieds" in comb:
            username = ACCOUNTS["classifieds"]["username"]
            password = ACCOUNTS["classifieds"]["password"]
            print(f"[LOGIN] Logging in to Classifieds...")
            print(f"[LOGIN] URL: {CLASSIFIEDS}/index.php?page=login")
            page.goto(f"{CLASSIFIEDS}/index.php?page=login", timeout=30000)
            page.locator("#email").fill(username)
            page.locator("#password").fill(password)
            page.get_by_role("button", name="Log in").click()

        if "shopping_admin" in comb:
            username = ACCOUNTS["shopping_admin"]["username"]
            password = ACCOUNTS["shopping_admin"]["password"]
            print(f"[LOGIN] Logging in to Shopping Admin...")
            print(f"[LOGIN] URL: {SHOPPING_ADMIN}")
            page.goto(f"{SHOPPING_ADMIN}", timeout=30000)
            page.get_by_placeholder("user name").fill(username)
            page.get_by_placeholder("password").fill(password)
            page.get_by_role("button", name="Sign in").click()

        if "gitlab" in comb:
            username = ACCOUNTS["gitlab"]["username"]
            password = ACCOUNTS["gitlab"]["password"]
            print(f"[LOGIN] Logging in to GitLab...")
            print(f"[LOGIN] URL: {GITLAB}/users/sign_in")
            page.goto(f"{GITLAB}/users/sign_in", timeout=30000)
            page.get_by_test_id("username-field").click()
            page.get_by_test_id("username-field").fill(username)
            page.get_by_test_id("username-field").press("Tab")
            page.get_by_test_id("password-field").fill(password)
            page.get_by_test_id("sign-in-button").click()

    except Exception as e:
        print(f"[LOGIN] Login failed: {e}")
        context_manager.__exit__(None, None, None)
        raise

    # Add port suffix to filename
    filename = f"{'.'.join(comb)}{port_suffix}_state.json"
    filepath = f"{auth_folder}/{filename}"
    context.storage_state(path=filepath)
    print(f"[LOGIN] Saved cookie to: {filepath}")

    context_manager.__exit__()


def get_site_comb_from_filepath(file_path: str) -> tuple[list[str], str]:
    """
    Parse site combination and port suffix from file path
    
    Returns:
        (site list, port suffix)
        e.g.: (['reddit', 'gitlab'], '_9997') or (['reddit'], '')
    """
    basename = os.path.basename(file_path)  # e.g.: reddit.gitlab_9997_state.json
    basename_no_ext = basename.rsplit("_state.json", 1)[0]  # reddit.gitlab_9997
    
    # Try to extract port suffix (if present)
    parts = basename_no_ext.split("_")
    if len(parts) > 1 and parts[-1].isdigit():
        # Has port suffix
        port_suffix = "_" + parts[-1]
        sites_part = "_".join(parts[:-1])
    else:
        # No port suffix
        port_suffix = ""
        sites_part = basename_no_ext
    
    comb = sites_part.split(".")
    return comb, port_suffix


def main(auth_folder: str = "./.auth", port_suffix: str = "", site_type: str = None, site_port: int = None) -> None:
    """
    Args:
        auth_folder: authentication folder
        port_suffix: port suffix, e.g. "_9997" or "_9999"
        site_type: site type
        site_port: site port
    """
    # Initialize sites and URLs
    init_sites_and_urls(site_type, site_port)
    
    print(f"\n{'='*60}")
    print(f"Starting automatic login process")
    print(f"Authentication folder: {auth_folder}")
    print(f"Port identifier: {port_suffix or 'default'}")
    if site_type and site_port:
        print(f"Target site: {site_type}, port: {site_port}")
    print(f"{'='*60}\n")
    
    # Print currently configured URLs
    print("[CONFIG] Currently configured URLs:")
    for site, url in zip(SITES, URLS):
        print(f"  - {site}: {url}")
    print()
    
    pairs = list(combinations(SITES, 2))

    with ThreadPoolExecutor(max_workers=8) as executor:
        for pair in pairs:
            # Auth doesn't work on this pair as they share the same cookie
            if "reddit" in pair and (
                "shopping" in pair or "shopping_admin" in pair
            ):
                continue
            executor.submit(
                renew_comb, list(sorted(pair)), auth_folder=auth_folder, port_suffix=port_suffix
            )

        for site in SITES:
            executor.submit(renew_comb, [site], auth_folder=auth_folder, port_suffix=port_suffix)
    
    print(f"\n[VERIFY] Starting verification of all cookies...")
    
    # parallel checking if the cookies are expired  
    futures = []
    cookie_files = list(glob.glob(f"{auth_folder}/*{port_suffix}_state.json"))
    print(f"[VERIFY] Found {len(cookie_files)} cookie file(s)")
    
    with ThreadPoolExecutor(max_workers=8) as executor:
        for c_file in cookie_files:
            comb, file_port_suffix = get_site_comb_from_filepath(c_file)
            for cur_site in comb:
                url = URLS[SITES.index(cur_site)]
                keyword = KEYWORDS[SITES.index(cur_site)]
                match = EXACT_MATCH[SITES.index(cur_site)]
                future = executor.submit(
                    is_expired, Path(c_file), url, keyword, match
                )
                futures.append((future, c_file, cur_site))

    print(f"\n[VERIFY] Verification results:")
    all_valid = True
    for future, c_file, site in futures:
        expired = future.result()
        if expired:
            print(f"  {c_file} ({site}) - expired")
            all_valid = False
        else:
            print(f"  {c_file} ({site}) - valid")
    
    if not all_valid:
        raise AssertionError("Some cookies have expired!")
    
    print(f"\n{'='*60}")
    print(f"All login states verified successfully!")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--site_list", nargs="+", default=[])
    parser.add_argument("--auth_folder", type=str, default="./.auth")
    parser.add_argument("--site_type", type=str, default="gitlab", help="Site type for resetting docker environment")
    parser.add_argument("--site_port", type=int, default=9999, help="Site port for resetting docker environment")
    args = parser.parse_args()
    
    # All ports add suffix
    port_suffix = f"_{args.site_port}"
    
    # Initialize sites and URLs (must be called before use)
    init_sites_and_urls(args.site_type, args.site_port)
    
    if not args.site_list:
        main(auth_folder=args.auth_folder, port_suffix=port_suffix, site_type=args.site_type, site_port=args.site_port)
    else:
        renew_comb(args.site_list, auth_folder=args.auth_folder, port_suffix=port_suffix)
