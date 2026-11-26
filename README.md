# Vinted Deal Bot

A Discord bot that watches Vinted for new listings matching my filters and posts them to a Discord channel within a minute, so I can catch good deals before other buyers.

<!-- Add a screenshot of a Discord alert here -->
![Discord alert](docs/alert.png)

## Why I built it

I resell clothes on Vinted. Good items at low prices are usually gone within minutes, and refreshing the app all day isn't realistic. This bot does the refreshing for me and only pings me about listings that match exactly what I'm looking for.

## Features

- Checks Vinted every 30 s - 5 min (configurable)
- Filters by category, search text, condition and price range (sent to Vinted's search)
- Extra exact filters for **brand** and **size**, done locally in the bot
- Posts each new match as a Discord embed: title, price, condition, brand, size, photo and a link
- Remembers which listings it already saw, so there are no duplicate alerts
- On startup it only records current listings, so it doesn't spam the channel with old ones
- Local **settings page** (`gui_server.py`) to pick brands, sizes and prices without editing `.env` by hand

## Tech stack

- **Python 3.10+**
- **discord.py**: Discord bot, embeds and the background task loop
- **requests**: HTTP calls to Vinted
- **python-dotenv**: configuration from `.env`
- Settings page: Python's built-in `http.server` + plain HTML/CSS/JavaScript

## How it works

1. On startup the bot opens the Vinted homepage, which gives an anonymous `access_token_web` cookie. The bot sends it as a `Bearer` token to Vinted's catalog API (`api.vinted.pl/svc-catalogue/items`).
2. Every `CHECK_INTERVAL` seconds it asks for the newest listings matching the search filters.
3. Listings it has already seen are skipped (their IDs are kept in a set).
4. New listings go through the brand/size filter. Brand, size and condition are read from the listing's `item_box` (`first_line` = brand, `second_line` = "size · condition").
5. Each match is sent to the Discord channel as an embed.
6. If the token expires (401/403), the bot gets a new one and retries once.

`requests` is synchronous, so the HTTP call runs in a separate thread (`asyncio.to_thread`) to keep the Discord bot responsive.

## Setup

### 1. Install

```bash
git clone https://github.com/KacperStepien05/<repo-name>.git
cd <repo-name>
pip install -r requirements.txt
```

### 2. Create a Discord bot

1. Go to https://discord.com/developers/applications -> **New Application**
2. **Bot** tab -> **Reset Token** -> copy the token
3. **OAuth2 -> URL Generator**: select `bot` with the permissions `Send Messages` and `Embed Links`
4. Open the generated link and add the bot to your server
5. In Discord, enable **Developer Mode** (Settings -> Advanced), right-click your channel -> **Copy Channel ID**

### 3. Configure

```bash
cp .env.example .env
```

Fill in `DISCORD_TOKEN` and `DISCORD_CHANNEL_ID`. For the filters, either edit `.env` directly or run the settings page:

```bash
python gui_server.py
```

### 4. Run

```bash
python bot.py
```

## Configuration

| Variable | Example | Meaning |
|---|---|---|
| `DISCORD_TOKEN` | | your bot token (keep it secret) |
| `DISCORD_CHANNEL_ID` | `1234567890` | channel for the alerts |
| `VINTED_BASEURL` | `https://www.vinted.pl` | Vinted country site (used to get the token) |
| `VINTED_API_URL` | `https://api.vinted.pl/svc-catalogue/items` | catalog API (optional, this is the default) |
| `CHECK_INTERVAL` | `60` | seconds between checks |
| `SEARCH_TEXT` | `jacket` | search text sent to Vinted |
| `CATALOG_IDS` | `1904` | Vinted category IDs (e.g. 1904 = men) |
| `STATUS_IDS` | `6,1,2` | conditions (6 = new with tags, 1 = new, 2 = very good, 3 = good, 4 = satisfactory) |
| `PRICE_FROM` / `PRICE_TO` | `0` / `300` | price range in PLN |
| `BRANDS` | `Nike, Levi's` | exact brand names (empty = all) |
| `SIZES` | `M, L` | exact sizes (empty = all) |

## Decisions and limitations

- **Unofficial API:** Vinted has no public API for this, so the bot uses the same catalog endpoint the website uses. It can change or start blocking requests at any time.
- **Adapting to Vinted's API change (Sept 2026):** the old `www.vinted.pl/api/v2/catalog/items` endpoint started returning 404. I wrote a small script that tested candidate endpoints, found the new `svc-catalogue` API with Bearer-token auth, inspected the new item format (`item_box`) and updated the parsing and filter names (`attribute_ids[...]`).
- **Rate limits:** the settings page offers 30 seconds as the shortest interval, to avoid hammering Vinted's servers.
- **Seen IDs live in memory:** after a restart the bot "forgets" what it saw. That's why the first check after startup only records listings instead of posting them.
- **Brand and size filters run locally:** Vinted's search filters by brand/size IDs, which are hard to look up, so the bot matches the brand and size names itself.

## Disclaimer

This is a personal project for my own use. Automated access may be against Vinted's terms of service, so use it responsibly, with reasonable intervals.
