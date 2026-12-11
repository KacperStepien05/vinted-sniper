# Vinted deal bot
# Checks Vinted for new listings that match my filters
# and sends them to a Discord channel.
# All settings come from the .env file.

import asyncio
import logging
import os
import time
from datetime import datetime, timezone

import discord
import requests
from discord.ext import tasks
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("VintedBot")


def read_list(name):
    # turns "Nike, Adidas" from .env into ["nike", "adidas"]
    value = os.getenv(name, "")
    result = []

    for part in value.split(","):
        part = part.strip().lower()
        if part != "":
            result.append(part)

    return result


# settings from .env (second value is the default)
DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")
DISCORD_CHANNEL_ID = int(os.getenv("DISCORD_CHANNEL_ID", "0"))
VINTED_URL = os.getenv("VINTED_BASEURL", "https://www.vinted.pl")
VINTED_API_URL = os.getenv("VINTED_API_URL", "https://api.vinted.pl/svc-catalogue/items")
CHECK_INTERVAL = int(os.getenv("CHECK_INTERVAL", "30"))
MAX_PAGES = int(os.getenv("MAX_PAGES", "5"))
PER_PAGE = 96

SEARCH_TEXT = os.getenv("SEARCH_TEXT", "")
CATALOG_IDS = os.getenv("CATALOG_IDS", "")
STATUS_IDS = os.getenv("STATUS_IDS", "6,1,2,3,4")
PRICE_FROM = os.getenv("PRICE_FROM", "0")
PRICE_TO = os.getenv("PRICE_TO", "300")

# brands and sizes are checked by the bot itself, not by Vinted
BRANDS = read_list("BRANDS")
SIZES = read_list("SIZES")

# Vinted status ids -> Polish names
CONDITION_BY_ID = {
    6: "Nowy z metką",
    1: "Nowy bez metki",
    2: "Bardzo dobry",
    3: "Dobry",
    4: "Zadowalający",
}

# the API writes the condition text in French, so translate it as a fallback
CONDITION_BY_TEXT = {
    "neuf avec étiquette": "Nowy z metką",
    "neuf sans étiquette": "Nowy bez metki",
    "très bon état": "Bardzo dobry",
    "bon état": "Dobry",
    "satisfaisant": "Zadowalający",
}

# since September 2026 Vinted calls the id filters attribute_ids[...]
search_params = {
    "search_text": SEARCH_TEXT,
    "attribute_ids[catalog]": CATALOG_IDS,
    "attribute_ids[status]": STATUS_IDS,
    "price_from": PRICE_FROM,
    "price_to": PRICE_TO,
    "order": "newest_first",
    "per_page": str(PER_PAGE),
}

# remove empty filters, the new API returns an error for them
SEARCH_PARAMS = {}
for key, value in search_params.items():
    if value:
        SEARCH_PARAMS[key] = value

# one session for all requests, so cookies and headers are kept
session = requests.Session()
session.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "application/json",
    "Accept-Language": "pl-PL,pl;q=0.9",
})

# ids of listings the bot already saw, so it doesn't send them twice
seen_ids = set()
first_check = True
pause_until = 0


def refresh_token():
    # the Vinted homepage gives an anonymous access_token_web cookie
    # the API wants it in the Authorization header as "Bearer <token>"
    try:
        session.get(VINTED_URL, timeout=15)
        token = session.cookies.get("access_token_web")

        if token:
            session.headers["Authorization"] = f"Bearer {token}"
            log.info("Vinted token refreshed")
        else:
            log.error("Vinted did not give an access token")

    except requests.RequestException as error:
        log.error(f"Could not get Vinted token: {error}")


def fetch_page(page):
    # returns the listings from one page, or None if something went wrong
    global pause_until
    params = {**SEARCH_PARAMS, "page": page}

    try:
        response = session.get(VINTED_API_URL, params=params, timeout=15)

        # 401 / 403 means the token expired, so get a new one and try again once
        if response.status_code in (401, 403):
            refresh_token()
            response = session.get(VINTED_API_URL, params=params, timeout=15)

        if response.status_code == 429:
            try:
                wait = int(response.headers.get("Retry-After", 300))
            except ValueError:
                wait = 300
            pause_until = time.time() + wait
            log.warning(f"Rate limited, pausing for {wait}s")
            return None

        if not response.ok:
            log.error(f"Vinted returned status {response.status_code}")
            return None

        return response.json().get("items", [])

    except requests.RequestException as error:
        log.error(f"Could not fetch page {page}: {error}")
        return None


def fetch_items(max_pages):
    # Vinted adds new listings in batches every ~2 min,
    # so one batch can have more than 96 new ones.
    # keep loading pages until we reach listings we already saw
    all_items = []

    for page in range(1, max_pages + 1):
        items = fetch_page(page)
        if not items:
            break

        all_items.extend(items)

        if any(str(item.get("id")) in seen_ids for item in items):
            break
        if len(items) < PER_PAGE:
            break
        if page == max_pages and max_pages > 1:
            log.warning(f"Reached {max_pages} pages, some listings may be missed")
            break

        time.sleep(1)

    return all_items


def get_price(item):
    # price can be a number or {"amount": "61.0", ...}
    price = item.get("price") or 0

    if isinstance(price, dict):
        price = price.get("amount", 0)

    return float(price)


def get_condition(item, text):
    # status id works in every language, the text is only a fallback
    status_id = item.get("status_id")

    if status_id is not None:
        try:
            return CONDITION_BY_ID.get(int(status_id), text)
        except (TypeError, ValueError):
            pass

    return CONDITION_BY_TEXT.get(text.lower(), text)


def get_details(item):
    # brand, size and condition are inside item_box, for example:
    #   first_line  -> "Carhartt"
    #   second_line -> "W27 | FR 36 · Très bon état"   (size · condition)
    item_box = item.get("item_box") or {}
    brand = (item_box.get("first_line") or "").strip()

    second_line = item_box.get("second_line") or ""

    if " · " in second_line:
        size, condition = second_line.split(" · ", 1)
    else:
        size = ""
        condition = second_line

    return brand, size.strip(), get_condition(item, condition.strip())


def get_item_url(item):
    # the API gives a link like "/items/123-name", so add the domain in front
    url = item.get("url") or f"/items/{item.get('id')}"

    if url.startswith("/"):
        url = VINTED_URL + url

    return url


def get_photo_url(item):
    photo = item.get("photo")

    if not isinstance(photo, dict):
        return None

    return photo.get("url") or photo.get("full_size_url")


def matches_filters(item):
    brand, size, condition = get_details(item)

    if BRANDS and brand.lower() not in BRANDS:
        return False

    # size can be "M" or "W27 | FR 36", so check each part
    if SIZES:
        size_parts = [part.strip().lower() for part in size.split("|")]
        found = False

        for part in size_parts:
            if part in SIZES:
                found = True

        if not found:
            return False

    return True


def build_embed(item):
    brand, size, condition = get_details(item)

    embed = discord.Embed(
        title=item.get("title") or "No title",
        url=get_item_url(item),
        color=discord.Color.green(),
        timestamp=datetime.now(timezone.utc),
    )

    embed.add_field(name="Price", value=f"{get_price(item):.0f} zł", inline=True)

    if condition:
        embed.add_field(name="Condition", value=condition, inline=True)
    if brand:
        embed.add_field(name="Brand", value=brand, inline=True)
    if size:
        embed.add_field(name="Size", value=size, inline=True)

    photo_url = get_photo_url(item)
    if photo_url:
        embed.set_thumbnail(url=photo_url)

    embed.set_footer(text=f"Vinted ID: {item.get('id')}")
    return embed


intents = discord.Intents.default()
bot = discord.Client(intents=intents)


@bot.event
async def on_ready():
    log.info(f"Logged in as {bot.user}, checking every {CHECK_INTERVAL}s")
    await asyncio.to_thread(refresh_token)
    if not check_vinted.is_running():
        check_vinted.start()


@tasks.loop(seconds=CHECK_INTERVAL)
async def check_vinted():
    global first_check

    if time.time() < pause_until:
        return

    channel = bot.get_channel(DISCORD_CHANNEL_ID)
    if channel is None:
        log.error("Discord channel not found, check DISCORD_CHANNEL_ID")
        return

    # first check only needs page 1, there is nothing to compare with yet
    max_pages = 1 if first_check else MAX_PAGES

    # requests is not async, so it runs in a separate thread
    # otherwise the whole bot would freeze while waiting for Vinted
    items = await asyncio.to_thread(fetch_items, max_pages)

    new_items = []
    for item in items:
        item_id = str(item.get("id"))
        if item_id not in seen_ids:
            new_items.append(item)
            seen_ids.add(item_id)

    # first check: only remember what is already there
    # without this the bot would send ~96 old listings at once
    if first_check:
        if not items:
            return
        first_check = False
        log.info(f"First check: remembered {len(new_items)} existing listings")
        return

    log.info(f"Fetched {len(items)} listings, {len(new_items)} new")

    for item in new_items:
        if not matches_filters(item):
            continue

        try:
            await channel.send(embed=build_embed(item))
            log.info(f"Sent: {item.get('title')} | {get_price(item):.0f} zł")
        except discord.HTTPException as error:
            log.error(f"Could not send item {item.get('id')}: {error}")


if __name__ == "__main__":
    # stop right away if the most important settings are missing
    if not DISCORD_TOKEN:
        raise ValueError("DISCORD_TOKEN is missing in .env")
    if not DISCORD_CHANNEL_ID:
        raise ValueError("DISCORD_CHANNEL_ID is missing in .env")

    bot.run(DISCORD_TOKEN)