"""Gateway for the Google Safe Browsing HTTP API."""

import asyncio
import os
from typing import Any, Dict, Optional

import aiohttp

from app.config import settings


async def check_url(url: str, api_key: Optional[str] = None) -> Dict[str, Any]:
    """Call Safe Browsing and return the normalized safety result."""
    effective_key = api_key or os.getenv("SAFE_BROWSING_API_KEY") or settings.safety.api_key
    if not effective_key:
        return {"safe": False, "threat_type": "API_KEY_MISSING"}

    endpoint = (
        "https://safebrowsing.googleapis.com/v4/threatMatches:find"
        f"?key={effective_key}"
    )
    payload = {
        "client": {"clientId": "hoverai", "clientVersion": "1.0.0"},
        "threatInfo": {
            "threatTypes": ["MALWARE", "SOCIAL_ENGINEERING", "UNWANTED_SOFTWARE"],
            "platformTypes": ["ANY_PLATFORM"],
            "threatEntryTypes": ["URL"],
            "threatEntries": [{"url": url}],
        },
    }
    timeout = aiohttp.ClientTimeout(total=settings.safety.check_timeout_seconds)

    try:
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.post(endpoint, json=payload) as response:
                if response.status != 200:
                    return {"safe": False, "threat_type": f"API_ERROR_{response.status}"}
                data = await response.json()
                matches = data.get("matches", [])
                return {
                    "safe": not matches,
                    "threat_type": matches[0]["threatType"] if matches else "NONE",
                }
    except asyncio.TimeoutError:
        return {"safe": False, "threat_type": "TIMEOUT"}
    except Exception:
        return {"safe": False, "threat_type": "UNKNOWN_ERROR"}
