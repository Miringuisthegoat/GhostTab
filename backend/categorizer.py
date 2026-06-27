"""
GhostTab Website Categorizer
Server-side domain categorization with keyword heuristics
(Mirrors the extension's client-side logic for backend validation)
"""

from urllib.parse import urlparse
import re

CATEGORY_MAP: dict[str, list[str]] = {
    "productive": [
        "github.com", "gitlab.com", "stackoverflow.com", "docs.google.com",
        "notion.so", "linear.app", "figma.com", "vercel.com", "netlify.com",
        "aws.amazon.com", "console.cloud.google.com", "azure.microsoft.com",
        "trello.com", "asana.com", "jira.atlassian.com", "clickup.com",
        "obsidian.md", "roamresearch.com", "airtable.com", "monday.com",
        "sheets.google.com", "drive.google.com", "calendar.google.com",
        "zoom.us", "meet.google.com", "teams.microsoft.com", "slack.com",
        "photopea.com", "canva.com", "adobe.com", "figma.com", "invisionapp.com",
        "cloudinary.com", "firebasestorage.googleapis.com", "tryhackme.com", "dropbox.com", "kraken.io",
        "mail.google.com", "outlook.com", "protonmail.com", "yahoo.com", "zoho.com", "aol.com", "icloud.com", "fastmail.com",
        "paypal.com", "stripe.com", "squareup.com", "venmo.com", "cash.app", "wise.com", "coinbase.com", "binance.com", "kraken.com",
        "linkedin.com", "indeed.com", "glassdoor.com", "monster.com", "ziprecruiter.com", "angel.co", "weworkremotely.com",
        "microworkers.com", "upwork.com", "fiverr.com", "freelancer.com", "peopleperhour.com", "guru.com", "toptal.com",
        "contabo.com", "digitalocean.com", "linode.com", "vultr.com", "ovh.com", "hetzner.com","hostinger.com","bluehost.com","siteground.com","godaddy.com",
        "booking.com", "airbnb.com", "expedia.com", "tripadvisor.com", "hotels.com", "kayak.com", "skyscanner.net",
        "uber.com", "lyft.com", "grubhub.com", "doordash.com", "postmates.com", "instacart.com", "uberEats.com", "deliveroo.com", "justeat.com",
        "notion.so","claude.ai","chat.openai.com","bard.google.com","gemini.google.com","perplexity.ai","openclaw.com","you.com",
        "deepseek.com","runwayml.com","midjourney.com","dall-e.com","stablediffusionweb.com","artbreeder.com","thispersondoesnotexist.com",
        "codepen.io","jsfiddle.net","replit.com","glitch.com","codesandbox.io","stackblitz.com","playcode.io", "codeanywhere.com","c9.io","codenvy.com","aws.amazon.com/cloud9",
        "M-Pesa Daraja.com","mpesa.com","safaricom.co.ke","airtelmoney.com","tigo.co.tz","mtn.co.ug","orange.com","vodafone.com", "africell.com",
        "ecobank.com","kcb.co.ke","equitybank.com", "absa.co.za","standardbank.com","fidelitybank.com","accessbank.com","gtbank.com","uba.com","zenithbank.com","firstbank.com",


    ],
    "educational": [
        "coursera.org", "udemy.com", "khanacademy.org", "edx.org", "mit.edu",
        "wikipedia.org", "britannica.com", "medium.com", "dev.to", "css-tricks.com",
        "smashingmagazine.com", "hackernoon.com", "arxiv.org", "scholar.google.com",
        "freecodecamp.org", "w3schools.com", "developer.mozilla.org", "javascript.info",
        "realpython.com", "towardsdatascience.com","ted","duolingo.com",
    ],
    "social_media": [
        "twitter.com", "x.com", "facebook.com", "instagram.com", "linkedin.com",
        "reddit.com", "tiktok.com", "snapchat.com", "pinterest.com", "tumblr.com",
        "discord.com", "telegram.org", "whatsapp.com", "mastodon.social",
    ],
    "entertainment": [
        "youtube.com", "netflix.com", "twitch.tv", "hulu.com", "disneyplus.com",
        "primevideo.com", "spotify.com", "soundcloud.com", "crunchyroll.com",
        "hbomax.com", "peacocktv.com", "vimeo.com", "dailymotion.com",
        "bandcamp.com", "mixcloud.com","lionafiq.com","spotify.com","apple.com","deezer.com",
        "soundcloud.com","radio.garden","fantasy.premierleague.com","espn.com","nba.com","mlb.com","nfl.com","nhl.com","eurosport.com","skysports.com",
        "imdb.com","rottentomatoes.com","metacritic.com","letterboxd.com","goodreads.com","comicvine.com","mangadex.org","imdb.com",
        "moviebox.ph","lookmovie.io","putlocker.vip","fmovies.to","123movieshub.to","solarmoviez.ru","watchserieshd.cc","yesmovies.ag","gomovies.sc",
        "f1net.dpdns.org/stream","pitsport.live/","motorsport.tv","formula1.com","nascar.com","indycar.com","wrc.com","dirtfish.com","speedcafe.com","motogp.com",
        
    ],
    "distracting": [
        "buzzfeed.com", "boredpanda.com", "9gag.com", "thechive.com", "imgur.com",
        "tumblr.com", "quora.com", "cheezburger.com", "ebaumsworld.com",
        "ifunny.co", "memedroid.com",
    ],
    "news": [
        "bbc.com", "cnn.com", "nytimes.com", "theguardian.com", "reuters.com",
        "apnews.com", "bloomberg.com", "wsj.com", "techcrunch.com", "theverge.com",
        "wired.com", "arstechnica.com", "engadget.com", "news.ycombinator.com",
        "axios.com", "theatlantic.com",
    ],
}

# Compiled for fast matching
_DOMAIN_INDEX: dict[str, str] = {}
for _cat, _domains in CATEGORY_MAP.items():
    for _d in _domains:
        _DOMAIN_INDEX[_d] = _cat


def extract_domain(url: str) -> str:
    """Extract clean hostname from URL"""
    try:
        parsed = urlparse(url if "://" in url else f"https://{url}")
        host = parsed.hostname or ""
        return re.sub(r"^www\.", "", host).lower()
    except Exception:
        return url.lower()


def categorize(domain: str) -> str:
    """
    Return category for a given domain.
    Tries exact match first, then partial match, then keyword heuristics.
    """
    clean = re.sub(r"^www\.", "", domain).lower()

    # Exact match
    if clean in _DOMAIN_INDEX:
        return _DOMAIN_INDEX[clean]

    # Partial match (e.g. subdomain of known domain)
    for known, cat in _DOMAIN_INDEX.items():
        if clean.endswith(known) or known.endswith(clean):
            return cat

    # Keyword heuristics
    if any(kw in clean for kw in ("mail", "email", "inbox")):
        return "productive"
    if any(kw in clean for kw in ("bank", "finance", "pay", "wallet")):
        return "productive"
    if any(kw in clean for kw in ("game", "play", "casino")):
        return "entertainment"
    if any(kw in clean for kw in ("shop", "store", "cart", "buy")):
        return "distracting"
    if any(kw in clean for kw in ("news", "blog", "post", "press")):
        return "news"
    if any(kw in clean for kw in ("learn", "course", "tutorial", "edu")):
        return "educational"

    return "uncategorized"


def categorize_url(url: str) -> str:
    """Convenience wrapper: categorize from full URL"""
    return categorize(extract_domain(url))
