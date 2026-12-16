
import json
import os
import re
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse, urlunparse
from urllib.request import Request, urlopen


TAVILY_BASE_URL = "https://api.tavily.com"
MAX_RESULTS = 5
MAX_EXTRACT_URLS = 3
REQUEST_TIMEOUT = 30
MAX_CONTENT_LENGTH = 5000


def _get_api_key():
    """Return the Tavily API key loaded from the environment."""
    return os.getenv("TAVILY_API_KEY", "").strip()


def _decode_response(raw_data):
    """Decode an HTTP response without silently losing invalid characters."""
    if isinstance(raw_data, str):
        return raw_data

    for encoding in ("utf-8", "utf-8-sig"):
        try:
            return raw_data.decode(encoding)
        except UnicodeDecodeError:
            continue

    return raw_data.decode("utf-8", errors="replace")


def _tavily_request(endpoint, payload):
    """
    Send a request to Tavily.

    Returns:
        (response_dict, error_message)
    """
    api_key = _get_api_key()

    if not api_key:
        return None, (
            "Tavily API key is missing. Add TAVILY_API_KEY to your "
            "project .env file and restart IRIS."
        )

    request_payload = dict(payload)
    request_payload["api_key"] = api_key

    url = f"{TAVILY_BASE_URL}/{endpoint.lstrip('/')}"
    body = json.dumps(request_payload).encode("utf-8")

    request = Request(
        url,
        data=body,
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "IRIS-Scout/1.0",
        },
        method="POST",
    )

    try:
        with urlopen(request, timeout=REQUEST_TIMEOUT) as response:
            raw_data = _decode_response(response.read())

        try:
            data = json.loads(raw_data)
        except json.JSONDecodeError:
            return None, "Tavily returned an invalid JSON response."

        if not isinstance(data, dict):
            return None, "Tavily returned an unexpected response format."

        return data, None

    except HTTPError as error:
        try:
            details = _decode_response(error.read())
            parsed = json.loads(details)
            message = (
                parsed.get("detail")
                or parsed.get("message")
                or parsed.get("error")
                or details
            )
        except Exception:
            message = "The service returned an HTTP error."

        if error.code == 401:
            return None, "Tavily rejected the API key. Check TAVILY_API_KEY."
        if error.code == 429:
            return None, "Tavily rate limit reached. Wait before trying again."
        if error.code == 400:
            return None, f"Tavily rejected the request: {message}"

        return None, f"Tavily request failed (HTTP {error.code}): {message}"

    except URLError as error:
        reason = getattr(error, "reason", "Unknown network error")
        return None, f"Could not connect to Tavily: {reason}"

    except TimeoutError:
        return None, "Tavily request timed out."

    except Exception as error:
        return None, f"Unexpected Tavily error: {error}"


def _validate_url(url):
    """Allow only valid HTTP and HTTPS URLs without embedded credentials."""
    if not isinstance(url, str):
        return False

    url = url.strip()

    if not url or len(url) > 2048:
        return False

    try:
        parsed = urlparse(url)

        if parsed.scheme not in ("http", "https"):
            return False

        if not parsed.hostname:
            return False

        if parsed.username or parsed.password:
            return False

        if any(character.isspace() for character in url):
            return False

        return True

    except (ValueError, TypeError):
        return False


def _normalise_extraction_url(url):
    """Remove fragments and tracking parameters for duplicate detection."""
    if not _validate_url(url):
        return None

    try:
        parsed = urlparse(url.strip())

        hostname = (parsed.hostname or "").lower()
        if hostname.startswith("www."):
            hostname = hostname[4:]

        # Keep the path because different documentation paths can contain
        # different technical information.
        path = parsed.path.rstrip("/") or "/"

        return urlunparse((
            parsed.scheme.lower(),
            hostname,
            path,
            "",
            "",
            "",
        ))

    except (ValueError, TypeError):
        return None


def _clean_text(value, limit=None):
    """Clean text returned by search or extraction services."""
    if not isinstance(value, str):
        return ""

    value = value.replace("\x00", "")
    value = value.replace("\r\n", "\n").replace("\r", "\n")

    # Remove control characters while preserving tabs and newlines.
    value = "".join(
        character
        for character in value
        if character in ("\n", "\t") or ord(character) >= 32
    )

    value = re.sub(r"[ \t]+", " ", value)
    value = re.sub(r"\n{3,}", "\n\n", value)
    value = value.strip()

    if limit and len(value) > limit:
        value = value[:limit].rstrip() + "\n[Content truncated by Scout.]"

    return value


def _search_web_data(
    query,
    include_domains=None,
    search_depth="basic",
    max_results=MAX_RESULTS,
):
    """
    Search the web using Tavily.

    Returns:
        (results_list, error_message)

    include_domains is a search preference, not a security boundary.
    Callers must validate returned domains themselves.
    """
    if not isinstance(query, str) or len(query.strip()) < 2:
        return [], "Enter a search query containing at least two characters."

    query = query.strip()[:500]

    if search_depth not in ("basic", "advanced", "fast", "ultra-fast"):
        search_depth = "basic"

    try:
        max_results = int(max_results)
    except (TypeError, ValueError):
        max_results = MAX_RESULTS

    max_results = max(1, min(max_results, 10))

    payload = {
        "query": query,
        "search_depth": search_depth,
        "topic": "general",
        "max_results": max_results,
        "include_answer": False,
        "include_raw_content": False,
    }

    if include_domains:
        clean_domains = []

        for domain in include_domains:
            if not isinstance(domain, str):
                continue

            domain = domain.strip().lower()
            domain = domain.removeprefix("https://")
            domain = domain.removeprefix("http://")
            domain = domain.removeprefix("www.")
            domain = domain.split("/")[0]

            if re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,}", domain):
                clean_domains.append(domain)

        if clean_domains:
            payload["include_domains"] = sorted(set(clean_domains))

    data, error = _tavily_request("search", payload)

    if error:
        return [], error

    raw_results = data.get("results", [])

    if not isinstance(raw_results, list):
        return [], "Tavily returned an invalid search-results list."

    results = []
    seen_urls = set()

    for item in raw_results:
        if not isinstance(item, dict):
            continue

        url = item.get("url", "")
        normalised_url = _normalise_extraction_url(url)

        if not normalised_url or normalised_url in seen_urls:
            continue

        seen_urls.add(normalised_url)

        results.append({
            "title": _clean_text(item.get("title", ""), 300),
            "url": url.strip(),
            "content": _clean_text(item.get("content", ""), MAX_CONTENT_LENGTH),
            "score": item.get("score", 0),
            "published_date": _clean_text(
                item.get("published_date", ""),
                50,
            ),
        })

    return results, None


def search_web(query):
    """Return a readable report containing web search results."""
    results, error = _search_web_data(query)

    if error:
        return f"SCOUT WEB SEARCH ERROR\n\n{error}"

    if not results:
        return (
            f"SCOUT WEB SEARCH\n\n"
            f"No useful search results were returned for: {query}"
        )

    lines = [
        "SCOUT WEB SEARCH",
        f"Query: {query}",
        f"Results found: {len(results)}",
        "",
    ]

    for index, result in enumerate(results, start=1):
        lines.extend([
            f"SOURCE {index}",
            f"Title: {result['title'] or 'Untitled'}",
            f"URL: {result['url']}",
        ])

        if result["published_date"]:
            lines.append(f"Published: {result['published_date']}")

        lines.extend([
            f"Content: {result['content'] or 'No preview available.'}",
            "",
        ])

    return "\n".join(lines).strip()


def extract_webpages(urls):
    """
    Extract readable page content from one URL or a list of URLs.

    Returns a formatted text report, preserving the existing Scout API.
    """
    if isinstance(urls, str):
        urls = [urls]

    if not isinstance(urls, (list, tuple)):
        return "SCOUT EXTRACTION ERROR\n\nProvide a URL or a list of URLs."

    clean_urls = []
    seen_urls = set()

    for url in urls:
        if not _validate_url(url):
            continue

        normalised_url = _normalise_extraction_url(url)

        if normalised_url and normalised_url not in seen_urls:
            seen_urls.add(normalised_url)
            clean_urls.append(url.strip())

        if len(clean_urls) >= MAX_EXTRACT_URLS:
            break

    if not clean_urls:
        return (
            "SCOUT EXTRACTION ERROR\n\n"
            "No valid HTTP or HTTPS URLs were provided."
        )

    data, error = _tavily_request(
        "extract",
        {
            "urls": clean_urls,
            "extract_depth": "advanced",
            "format": "text",
        },
    )

    if error:
        return f"SCOUT EXTRACTION ERROR\n\n{error}"

    raw_results = data.get("results", [])

    if not isinstance(raw_results, list):
        return (
            "SCOUT EXTRACTION ERROR\n\n"
            "Tavily returned an invalid extraction response."
        )

    extracted = []
    failed = []
    results_by_url = {}

    for item in raw_results:
        if not isinstance(item, dict):
            continue

        key = _normalise_extraction_url(item.get("url", ""))
        if key:
            results_by_url[key] = item

    for index, requested_url in enumerate(clean_urls, start=1):
        key = _normalise_extraction_url(requested_url)
        item = results_by_url.get(key)

        if not item:
            failed.append((requested_url, "No extraction result returned."))
            continue

        content = _clean_text(
            item.get("raw_content") or item.get("content") or "",
            MAX_CONTENT_LENGTH,
        )

        if not content:
            failed.append((requested_url, "The page returned no readable content."))
            continue

        title = _clean_text(item.get("title", ""), 300) or "Untitled page"

        extracted.append({
            "url": requested_url,
            "title": title,
            "content": content,
        })

    lines = [
        "SCOUT WEBPAGE EXTRACTION",
        f"Requested: {len(clean_urls)}",
        f"Successfully extracted: {len(extracted)}",
        f"Failed: {len(failed)}",
        "",
    ]

    for index, item in enumerate(extracted, start=1):
        lines.extend([
            f"SOURCE {index}",
            f"Title: {item['title']}",
            f"URL: {item['url']}",
            "Extracted content:",
            item["content"],
            "",
        ])

    if failed:
        lines.append("EXTRACTION FAILURES")

        for url, reason in failed:
            lines.append(f"- {url}: {reason}")

        lines.append("")

    if not extracted:
        lines.append("Scout could not extract readable content from these pages.")

    return "\n".join(lines).strip()


def research_web(query):
    """Search the web and extract content from the best available results."""
    results, error = _search_web_data(
        query,
        search_depth="advanced",
        max_results=MAX_RESULTS,
    )

    if error:
        return f"SCOUT RESEARCH ERROR\n\n{error}"

    if not results:
        return (
            "SCOUT RESEARCH REPORT\n\n"
            f"No useful sources were found for: {query}"
        )

    selected = results[:MAX_EXTRACT_URLS]
    extraction_report = extract_webpages(
        [item["url"] for item in selected]
    )

    lines = [
        "SCOUT RESEARCH REPORT",
        f"Query: {query}",
        f"Search results: {len(results)}",
        f"Selected for extraction: {len(selected)}",
        "",
        "SEARCH SOURCES",
    ]

    for index, item in enumerate(results, start=1):
        lines.extend([
            f"{index}. {item['title'] or 'Untitled'}",
            f"URL: {item['url']}",
            f"Preview: {item['content'] or 'No preview available.'}",
            "",
        ])

    lines.extend([
        "EXTRACTED EVIDENCE",
        extraction_report,
        "",
        "SCOUT LIMITATIONS",
        "- Search ranking is not proof that a claim is correct.",
        "- Extracted text has not been independently fact-checked.",
        "- Scout does not execute or test code.",
        "- Advisor should interpret the collected evidence before presenting conclusions.",
    ])

    return "\n".join(lines).strip()
