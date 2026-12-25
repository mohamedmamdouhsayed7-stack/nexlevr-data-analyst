"""Live API extractors for Wikimedia Pageviews and Frankfurter ECB FX rates."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any

from .config import BrandSpec, PipelineConfig


@dataclass(frozen=True)
class BrandTrafficRow:
    metric_date: str
    brand: str
    segment: str
    article: str
    views: int


@dataclass(frozen=True)
class FxRateRow:
    rate_date: str
    base_currency: str
    target_currency: str
    rate: float


def _fetch_json(url: str, user_agent: str, retries: int = 3, backoff_sec: float = 1.5) -> dict[str, Any]:
    """Fetch JSON from a public HTTP endpoint with exponential backoff retries."""
    last_error: Exception | None = None
    for attempt in range(retries):
        req = urllib.request.Request(url, headers={"User-Agent": user_agent})
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            last_error = exc
            if attempt < retries - 1:
                time.sleep(backoff_sec * (2**attempt))
    raise RuntimeError(f"Failed to fetch {url} after {retries} attempts: {last_error}") from last_error


def fetch_brand_pageviews(
    brand: BrandSpec,
    start_date: date,
    end_date: date,
    user_agent: str,
) -> list[BrandTrafficRow]:
    """Pull daily user pageviews for a brand's Wikipedia page from Wikimedia REST API."""
    article_encoded = urllib.parse.quote(brand.article, safe="()_")
    start_str = start_date.strftime("%Y%m%d")
    end_str = end_date.strftime("%Y%m%d")
    url = (
        "https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/"
        f"en.wikipedia/all-access/user/{article_encoded}/daily/{start_str}/{end_str}"
    )
    payload = _fetch_json(url, user_agent=user_agent)
    rows: list[BrandTrafficRow] = []
    for item in payload.get("items", []):
        ts = str(item["timestamp"])[:8]
        iso_date = datetime.strptime(ts, "%Y%m%d").strftime("%Y-%m-%d")
        rows.append(
            BrandTrafficRow(
                metric_date=iso_date,
                brand=brand.name,
                segment=brand.segment,
                article=brand.article,
                views=int(item["views"]),
            )
        )
    return rows


def fetch_fx_rates(
    base_currency: str,
    target_codes: list[str],
    start_date: date,
    end_date: date,
    user_agent: str,
) -> list[FxRateRow]:
    """Pull daily ECB FX rates from Frankfurter API for the requested date window."""
    targets = ",".join(target_codes)
    url = (
        f"https://api.frankfurter.app/{start_date.isoformat()}..{end_date.isoformat()}"
        f"?from={urllib.parse.quote(base_currency)}&to={urllib.parse.quote(targets)}"
    )
    payload = _fetch_json(url, user_agent=user_agent)
    rates_by_date: dict[str, dict[str, float]] = payload.get("rates", {})
    rows: list[FxRateRow] = []
    for rate_date in sorted(rates_by_date.keys()):
        for code, val in sorted(rates_by_date[rate_date].items()):
            rows.append(
                FxRateRow(
                    rate_date=rate_date,
                    base_currency=base_currency,
                    target_currency=code,
                    rate=float(val),
                )
            )
    return rows


def extract_all(
    config: PipelineConfig,
    as_of_date: date | None = None,
) -> tuple[list[BrandTrafficRow], list[FxRateRow], date, date]:
    """Extract both brand traffic and FX datasets for the configured lookback window.

    Uses yesterday as the default end date because Wikimedia finalizes daily pageviews
    after UTC midnight.
    """
    end_date = as_of_date or (date.today() - timedelta(days=1))
    start_date = end_date - timedelta(days=config.lookback_days - 1)

    traffic_rows: list[BrandTrafficRow] = []
    for brand in config.brands:
        traffic_rows.extend(
            fetch_brand_pageviews(
                brand=brand,
                start_date=start_date,
                end_date=end_date,
                user_agent=config.user_agent,
            )
        )

    target_codes = [c.code for c in config.currencies]
    fx_rows = fetch_fx_rates(
        base_currency=config.base_currency,
        target_codes=target_codes,
        start_date=start_date,
        end_date=end_date,
        user_agent=config.user_agent,
    )
    return traffic_rows, fx_rows, start_date, end_date
