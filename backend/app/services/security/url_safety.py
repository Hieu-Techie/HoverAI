from cachetools import TTLCache

from app.config import settings
from app.gateway.safebrowsing_gateway import check_url

# Cache lưu URL kết quả — số lượng và TTL đọc từ config.
url_cache = TTLCache(
    maxsize=settings.safety.cache_maxsize,
    ttl=settings.safety.cache_ttl_seconds,
)

async def check_url_with_safe_browsing(url: str) -> dict:
    """FR2.1: kiểm tra URL, cache 1 giờ và fail-closed khi không xác minh được."""
    # Trả về ngay lập tức nếu URL đã được quét trước đó
    if url in url_cache:
        return url_cache[url]

    result = await check_url(url)
    threat_type = str(result.get("threat_type", ""))
    if threat_type not in {"API_KEY_MISSING", "TIMEOUT", "UNKNOWN_ERROR"} and not threat_type.startswith("API_ERROR_"):
        url_cache[url] = result
    return result