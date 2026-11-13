"""Gateway for YouTube transcript SDK access and normalization."""

from typing import Any, Dict, Sequence

from youtube_transcript_api import (  # type: ignore[import]
    NoTranscriptFound,
    TranscriptsDisabled,
    YouTubeTranscriptApi,
)

from app.config import settings


def fetch_transcript(video_id: str, preferred_languages: Sequence[str]) -> Dict[str, Any]:
    """Fetch and normalize a YouTube transcript using the v1.x SDK."""
    api = YouTubeTranscriptApi()
    result = None
    language = None

    try:
        result = api.fetch(video_id, languages=list(preferred_languages))
        language = getattr(result, "language_code", "vi/en")
    except NoTranscriptFound:
        pass
    except TranscriptsDisabled:
        return {"transcript": None, "note": "TRANSCRIPT_DISABLED"}
    except Exception:
        return {"transcript": None, "note": "TRANSCRIPT_ERROR"}

    if result is None:
        try:
            transcript_list = api.list(video_id)
            chosen = None
            for transcript in transcript_list:
                if chosen is None or (chosen.is_generated and not transcript.is_generated):
                    chosen = transcript
            if chosen is not None:
                result = api.fetch(video_id, languages=[chosen.language_code])
                language = chosen.language_code
        except TranscriptsDisabled:
            return {"transcript": None, "note": "TRANSCRIPT_DISABLED"}
        except NoTranscriptFound:
            return {"transcript": None, "note": "TRANSCRIPT_NOT_FOUND"}
        except Exception:
            try:
                result = api.fetch(video_id)
                language = getattr(result, "language_code", None)
            except TranscriptsDisabled:
                return {"transcript": None, "note": "TRANSCRIPT_DISABLED"}
            except NoTranscriptFound:
                return {"transcript": None, "note": "TRANSCRIPT_NOT_FOUND"}
            except Exception:
                return {"transcript": None, "note": "TRANSCRIPT_ERROR"}

    if result is None:
        return {"transcript": None, "note": "TRANSCRIPT_NOT_FOUND"}

    def _get_text(snippet: Any) -> str:
        if hasattr(snippet, "text"):
            return snippet.text or ""
        if isinstance(snippet, dict):
            return snippet.get("text", "")
        return ""

    full_text = " ".join(_get_text(snippet) for snippet in result).strip()
    return {
        "transcript": full_text[:settings.extraction.transcript_max_chars],
        "transcript_length": len(full_text),
        "language": language or getattr(result, "language_code", None),
        "is_auto_generated": getattr(result, "is_generated", False),
        "note": None,
    }
