from cachetools import TTLCache

from app.config import settings
from app.gateway.safebrowsing_gateway import check_url

url_cache = TTLCache(
    maxsize=settings.safety.cache_maxsize,
    ttl=settings.safety.cache_ttl_seconds,
)

async def check_url_with_safe_browsing(url: str) -> dict:
    if url in url_cache:
        return url_cache[url]

    result = await check_url(url)
    threat_type = str(result.get("threat_type", ""))
    if threat_type not in {"API_KEY_MISSING", "TIMEOUT", "UNKNOWN_ERROR"} and not threat_type.startswith("API_ERROR_"):
        url_cache[url] = result
    return result