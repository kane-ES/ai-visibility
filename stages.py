"""
stages.py - real per-domain stage logic shared by the orchestrator and the
manual-mode scripts.

Stage 2 (keyword extraction) is fully automated: reading a homepage title has
no scale or blocking risk. Only the Google search (stage 3) needs a human in
manual mode, so it lives in build_competitor_worklist.py / ingest.
"""

import re
from urllib.parse import quote_plus

from bs4 import BeautifulSoup

import config
import common

# Separators a brand title tends to use: "Brand | Tagline", "Brand - Desc", etc.
_TITLE_SPLIT = re.compile(r"\s*[|\-–—:·•]\s*")


def _clean_keyword(title, domain):
    """Turn a raw <title> into a searchable topic: drop the segment that is just
    the brand name (matches the domain), keep the most descriptive remaining
    part. Falls back to the full title if nothing else is left."""
    brand = common.host_of(domain).split(".")[0].lower()
    segments = [s.strip() for s in _TITLE_SPLIT.split(title) if s.strip()]
    descriptive = [s for s in segments if brand not in s.lower().replace(" ", "")]
    if descriptive:
        # longest descriptive segment is usually the topic, not the tagline fluff
        return max(descriptive, key=len)
    return title.strip()


def extract_target_keyword(domain):
    """
    PLAN stage 2. Fetch homepage, read the <title>, derive the target keyword.

    Returns a dict: {ok, keyword, raw_title, reason}. Fail-closed: if the page
    can't be fetched or has no title, ok=False and the caller skips the domain.
    """
    url = common.normalize_domain(domain)
    resp = common.fetch(url)
    if resp is None or resp.status_code >= 400:
        code = "no response" if resp is None else f"http {resp.status_code}"
        return {"ok": False, "keyword": "", "raw_title": "", "reason": code}
    try:
        soup = BeautifulSoup(resp.text, "html.parser")
        title_tag = soup.find("title")
        raw_title = title_tag.get_text(strip=True) if title_tag else ""
    except Exception as e:
        return {"ok": False, "keyword": "", "raw_title": "", "reason": f"parse error: {str(e)[:60]}"}

    if not raw_title:
        return {"ok": False, "keyword": "", "raw_title": "", "reason": "no title tag"}

    return {"ok": True, "keyword": _clean_keyword(raw_title, domain),
            "raw_title": raw_title, "reason": ""}


def google_search_url(keyword, market):
    """The exact country-specific Google search a person (or the future API) runs."""
    serp = config.MARKET_SERP.get(market, config.MARKET_SERP[config.DEFAULT_MARKET])
    return (f"https://www.{serp['google_domain']}/search"
            f"?q={quote_plus(keyword)}&gl={serp['gl']}&hl={serp['hl']}")


def aiv_report_url(domain, competitors):
    """
    The Semrush AI-visibility report link for a person to open and capture.

    If config.AIV_REPORT_URL_TEMPLATE is set (grabbed once from the account), we
    deep-link straight to the Missing report for this domain. Otherwise we hand
    back the toolkit entry point and rely on the written steps in the worklist.
    {domain} and {competitors} placeholders are filled if present.
    """
    tmpl = config.AIV_REPORT_URL_TEMPLATE
    if not tmpl:
        return config.AIV_TOOLKIT_URL
    host = common.host_of(domain)
    comps = quote_plus(",".join(competitors)) if competitors else ""
    try:
        return tmpl.format(domain=quote_plus(host), competitors=comps)
    except Exception:
        # a template with stray braces shouldn't break the batch
        return config.AIV_TOOLKIT_URL
