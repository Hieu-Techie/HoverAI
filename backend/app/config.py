"""Tập trung tất cả tham số cấu hình — đọc từ .env, không hardcode.

Mọi service/route import ``settings`` từ đây thay vì tự khai báo hằng số.
Thay đổi giá trị → sửa .env, KHÔNG sửa code.

Ví dụ:
    from app.config import settings
    text = text[:settings.extraction.summary_max_chars]
"""

from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings


# ---------------------------------------------------------------------------
# Nhóm cấu hình con (nested models)
# ---------------------------------------------------------------------------

class GeminiConfig(BaseSettings):
    """Cấu hình Google Gemini API."""

    api_key: str = Field(default="", description="Gemini API key (BYOK fallback)")
    model: str = Field(default="gemini-3.5-flash-lite", description="Model mặc định")
    fallback_models: List[str] = Field(
        default=["gemini-3.5-flash-lite", "gemini-3.5-flash"],
        description="Danh sách model thử lần lượt khi gặp 429/404",
    )
    timeout_seconds: int = Field(default=20, description="Timeout cho mỗi lần gọi Gemini (giây)")

    model_config = {"env_prefix": "GEMINI_"}


class ExtractionConfig(BaseSettings):
    """Cấu hình trích xuất nội dung (article, product, video)."""

    max_html_bytes: int = Field(
        default=5 * 1024 * 1024,
        description="Giới hạn HTML tối đa (bytes) khi tải trang",
    )
    fetch_timeout_seconds: int = Field(default=10, description="Timeout tải HTML (giây)")
    summary_max_chars: int = Field(
        default=30_000,
        description="Số ký tự tối đa gửi cho Gemini để tóm tắt bài viết/sản phẩm",
    )
    transcript_max_chars: int = Field(
        default=10_000,
        description="Số ký tự tối đa transcript gửi cho Gemini",
    )
    description_max_chars: int = Field(
        default=2_500,
        description="Số ký tự tối đa mô tả video gửi cho Gemini",
    )
    metadata_prediction_min_description_chars: int = Field(
        default=30,
        description="Độ dài mô tả tối thiểu để tóm tắt video từ metadata",
    )
    video_max_html_bytes: int = Field(
        default=512_000,
        description="Giới hạn HTML khi fetch OG tags cho video (bytes)",
    )
    oembed_timeout_seconds: int = Field(default=5, description="Timeout oEmbed API (giây)")
    page_fetch_timeout_seconds: int = Field(
        default=8, description="Timeout fetch HTML video page (giây)"
    )
    jina_base_url: str = Field(
        default="https://r.jina.ai", description="Base URL của Jina Reader API"
    )
    jina_timeout_article: int = Field(
        default=30, description="Timeout Jina Reader cho bài viết (giây)"
    )
    jina_timeout_product: int = Field(
        default=15, description="Timeout Jina Reader cho sản phẩm (giây)"
    )
    jina_min_text_length: int = Field(
        default=100, description="Độ dài tối thiểu của markdown từ Jina Reader"
    )
    page_user_agent: str = Field(
        default="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36",
        description="User-Agent dùng khi gateway tải HTML trang (HTTP header)",
    )
    page_accept_language: str = Field(
        default="vi-VN,vi;q=0.9,en-US;q=0.8,en;q=0.7",
        description="Accept-Language dùng khi gateway tải HTML trang",
    )
    page_max_redirects: int = Field(
        default=5,
        description="Số lần redirect tối đa khi gateway tải HTML trang",
    )
    api_key_max_chars: int = Field(
        default=200,
        description="Số ký tự tối đa của API key nhận từ client",
    )
    page_title_max_chars: int = Field(
        default=500,
        description="Số ký tự tối đa tiêu đề trang nhận từ client",
    )
    video_description_input_max_chars: int = Field(
        default=5_000,
        description="Số ký tự tối đa mô tả video nhận từ client",
    )
    channel_max_chars: int = Field(
        default=200,
        description="Số ký tự tối đa tên kênh video nhận từ client",
    )
    platform_max_chars: int = Field(
        default=50,
        description="Số ký tự tối đa tên nền tảng video nhận từ client",
    )
    jina_title_min_chars: int = Field(
        default=10,
        description="Độ dài tối thiểu tiêu đề parse từ Jina Markdown",
    )
    jina_title_max_chars: int = Field(
        default=200,
        description="Độ dài tối đa tiêu đề parse từ Jina Markdown",
    )
    jina_paragraph_min_chars: int = Field(
        default=30,
        description="Độ dài tối thiểu paragraph parse từ Jina Markdown",
    )
    jina_paragraph_max_chars: int = Field(
        default=500,
        description="Độ dài tối đa paragraph parse từ Jina Markdown",
    )

    model_config = {"env_prefix": "EXTRACTION_"}


class DeepScanConfig(BaseSettings):
    """Cấu hình Deep Scan (tải audio + phân tích bằng Gemini Files API)."""

    total_timeout_seconds: int = Field(default=180, description="Timeout tổng pipeline (giây)")
    download_timeout_seconds: int = Field(default=120, description="Timeout tải audio (giây)")
    upload_wait_timeout_seconds: int = Field(
        default=60, description="Timeout chờ file ACTIVE trên Gemini (giây)"
    )
    analysis_timeout_seconds: int = Field(
        default=120, description="Timeout phân tích audio (giây)"
    )
    max_audio_seconds: int = Field(default=300, description="Cắt video tối đa (giây)")
    max_file_size_bytes: int = Field(
        default=50 * 1024 * 1024, description="Giới hạn file audio (bytes)"
    )
    cookie_header_max_chars: int = Field(
        default=20_000,
        description="Số ký tự tối đa cookie header nhận từ extension",
    )

    model_config = {"env_prefix": "DEEPSCAN_"}


class SafetyConfig(BaseSettings):
    """Cấu hình kiểm tra an toàn URL."""

    api_key: str = Field(default="", description="Google Safe Browsing API key")
    check_timeout_seconds: float = Field(
        default=1.4, description="Timeout gọi Safe Browsing API (giây)"
    )
    cache_ttl_seconds: int = Field(default=3600, description="TTL cache URL (giây)")
    cache_maxsize: int = Field(default=1000, description="Số URL tối đa trong cache")
    anchor_text_max_chars: int = Field(
        default=500,
        description="Số ký tự tối đa anchor text nhận từ client",
    )

    model_config = {"env_prefix": "SAFETY_"}


class RagConfig(BaseSettings):
    """Cấu hình chunking, embedding và persistent vector store cho RAG."""

    chunk_size: int = Field(
        default=512,
        description="Số token tối đa trong mỗi chunk RAG",
    )
    chunk_overlap: int = Field(
        default=51,
        description="Số token overlap giữa các chunk RAG (xấp xỉ 10%)",
    )
    top_k_results: int = Field(
        default=3,
        description="Số chunk mặc định trả về cho một truy vấn RAG",
    )
    embedding_model: str = Field(
        default="all-MiniLM-L6-v2",
        description="Tên model sentence-transformers dùng tạo embedding",
    )
    collection_name: str = Field(
        default="hoverai_documents",
        description="Tên collection ChromaDB lưu tài liệu HoverAI",
    )
    persist_dir: str = Field(
        default="./chromadb_data",
        description="Thư mục lưu ChromaDB persistent trên máy local",
    )
    question_max_chars: int = Field(
        default=2_000,
        description="Số ký tự tối đa câu hỏi semantic search",
    )
    context_max_chars: int = Field(
        default=12_000,
        description="Số ký tự tối đa context gửi cho Gemini trong RAG",
    )
    max_output_chars: int = Field(
        default=4_000,
        description="Số ký tự tối đa câu trả lời streaming RAG",
    )
    stream_timeout_seconds: int = Field(
        default=120,
        description="Timeout tổng cho Gemini RAG streaming (giây)",
    )

    model_config = {"env_prefix": "RAG_"}


class ServerConfig(BaseSettings):
    """Cấu hình server FastAPI."""

    host: str = Field(default="127.0.0.1")
    port: int = Field(default=8000)
    debug: bool = Field(default=False)

    model_config = {"env_prefix": "SERVER_"}


# ---------------------------------------------------------------------------
# Config gốc (singleton)
# ---------------------------------------------------------------------------

class AppConfig(BaseSettings):
    """Config gốc — gom tất cả nhóm con, đọc từ .env một lần duy nhất.

    Import:
        from app.config import settings
    """

    # Server
    host: str = Field(default="127.0.0.1")
    port: int = Field(default=8000)
    debug: bool = Field(default=False)

    # Nested configs — khởi tạo với giá trị mặc định
    gemini: GeminiConfig = Field(default_factory=GeminiConfig)
    extraction: ExtractionConfig = Field(default_factory=ExtractionConfig)
    deepscan: DeepScanConfig = Field(default_factory=DeepScanConfig)
    safety: SafetyConfig = Field(default_factory=SafetyConfig)
    rag: RagConfig = Field(default_factory=RagConfig)

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "extra": "ignore",  # bỏ qua biến .env không liên quan
    }


# Singleton — import ở mọi nơi cần config
settings = AppConfig()
