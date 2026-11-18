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
    """Cấu hình Google Gemini & Đa mô hình LLM (Multi-Provider BYOK)."""

    provider: str = Field(
        default="gemini",
        description="Nhà cung cấp LLM mặc định: gemini | openai | anthropic | openrouter | groq | deepseek | ollama | custom",
    )
    api_key: str = Field(default="", description="API key mặc định (BYOK fallback)")
    model: str = Field(default="gemini-3.5-flash-lite", description="Model mặc định")
    fallback_models: List[str] = Field(
        default=["gemini-3.5-flash-lite", "gemini-3.5-flash"],
        description="Danh sách model Gemini thử lần lượt khi gặp 429/404",
    )
    base_url: str = Field(
        default="",
        description="Base URL tùy chỉnh cho LLM provider (để trống sẽ dùng URL mặc định của provider)",
    )
    openai_base_url: str = Field(
        default="https://api.openai.com/v1",
        description="Base URL mặc định cho OpenAI API",
    )
    anthropic_base_url: str = Field(
        default="https://api.anthropic.com/v1",
        description="Base URL mặc định cho Anthropic Claude API",
    )
    anthropic_version: str = Field(
        default="2023-06-01",
        description="Phiên bản giao thức header anthropic-version",
    )
    anthropic_max_tokens: int = Field(
        default=1024,
        description="Số token đầu ra tối đa cho Anthropic Messages API (token)",
    )
    openrouter_base_url: str = Field(
        default="https://openrouter.ai/api/v1",
        description="Base URL mặc định cho OpenRouter API",
    )
    groq_base_url: str = Field(
        default="https://api.groq.com/openai/v1",
        description="Base URL mặc định cho Groq Cloud API",
    )
    deepseek_base_url: str = Field(
        default="https://api.deepseek.com/v1",
        description="Base URL mặc định cho DeepSeek API",
    )
    ollama_base_url: str = Field(
        default="http://127.0.0.1:11434/v1",
        description="Base URL mặc định cho Ollama local server",
    )
    ollama_default_key: str = Field(
        default="ollama-local",
        description="Giá trị key nội bộ đại diện cho kết nối Ollama không cần API key",
    )
    provider_max_chars: int = Field(
        default=50,
        description="Số ký tự tối đa tên provider nhận từ client (ký tự)",
    )
    model_name_max_chars: int = Field(
        default=150,
        description="Số ký tự tối đa tên model nhận từ client (ký tự)",
    )
    base_url_max_chars: int = Field(
        default=500,
        description="Số ký tự tối đa base_url nhận từ client (ký tự)",
    )
    timeout_seconds: int = Field(default=20, description="Timeout cho mỗi lần gọi LLM (giây)")

    model_config = {"env_prefix": "GEMINI_"}


class ExtractionConfig(BaseSettings):
    """Cấu hình trích xuất nội dung (article, product, video)."""

    max_html_bytes: int = Field(
        default=5 * 1024 * 1024,
        description="Giới hạn HTML tối đa (bytes) khi tải trang",
    )
    fetch_timeout_seconds: int = Field(default=10, description="Timeout tải HTML (giây)")
    fetch_max_retries: int = Field(
        default=3,
        description="Số lần thử tải lại HTML tối đa khi gặp trang rỗng/challenge (lần)",
    )
    fetch_retry_delay_seconds: float = Field(
        default=0.5,
        description="Thời gian chờ giữa các lần thử tải lại HTML (giây)",
    )
    min_visible_text_chars: int = Field(
        default=1_000,
        description="Ngưỡng ký tự văn bản hiển thị tối thiểu để không coi là trang trống/challenge (ký tự)",
    )
    trafilatura_min_text_chars: int = Field(
        default=80,
        description="Số ký tự tối thiểu hợp lệ khi trích xuất bài viết bằng Trafilatura (ký tự)",
    )
    low_quality_short_text_chars: int = Field(
        default=300,
        description="Ngưỡng ký tự bài ngắn khi kiểm tra chất lượng nội dung (ký tự)",
    )
    low_quality_min_nav_elements: int = Field(
        default=2,
        description="Số thẻ điều hướng tối thiểu để đánh dấu bài ngắn là chất lượng thấp (thẻ)",
    )
    low_quality_min_link_elements: int = Field(
        default=8,
        description="Số thẻ liên kết tối thiểu để đánh dấu bài ngắn là chất lượng thấp (thẻ)",
    )
    low_quality_nav_ratio_threshold: float = Field(
        default=0.5,
        description="Tỷ lệ văn bản điều hướng tối đa cho phép trên tổng văn bản (tỷ lệ 0-1)",
    )
    summary_max_chars: int = Field(
        default=30_000,
        description="Số ký tự tối đa gửi cho Gemini để tóm tắt bài viết/sản phẩm (ký tự)",
    )
    transcript_max_chars: int = Field(
        default=10_000,
        description="Số ký tự tối đa transcript gửi cho Gemini (ký tự)",
    )
    preferred_transcript_langs: List[str] = Field(
        default=["vi", "en"],
        description="Danh sách mã ngôn ngữ ưu tiên khi lấy phụ đề YouTube",
    )
    description_max_chars: int = Field(
        default=2_500,
        description="Số ký tự tối đa mô tả video gửi cho Gemini (ký tự)",
    )
    metadata_prediction_min_description_chars: int = Field(
        default=30,
        description="Độ dài mô tả tối thiểu để tóm tắt video từ metadata (ký tự)",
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
        default=100, description="Độ dài tối thiểu của markdown từ Jina Reader (ký tự)"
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
        description="Số lần redirect tối đa khi gateway tải HTML trang (lần)",
    )
    api_key_max_chars: int = Field(
        default=200,
        description="Số ký tự tối đa của API key nhận từ client (ký tự)",
    )
    page_title_max_chars: int = Field(
        default=500,
        description="Số ký tự tối đa tiêu đề trang nhận từ client (ký tự)",
    )
    video_description_input_max_chars: int = Field(
        default=5_000,
        description="Số ký tự tối đa mô tả video nhận từ client (ký tự)",
    )
    channel_max_chars: int = Field(
        default=200,
        description="Số ký tự tối đa tên kênh video nhận từ client (ký tự)",
    )
    platform_max_chars: int = Field(
        default=50,
        description="Số ký tự tối đa tên nền tảng video nhận từ client (ký tự)",
    )
    product_default_best_rating: int = Field(
        default=5,
        description="Thang điểm đánh giá sản phẩm mặc định (điểm)",
    )
    product_h1_min_chars: int = Field(
        default=3,
        description="Số ký tự tối thiểu của thẻ H1 để nhận làm tên sản phẩm (ký tự)",
    )
    product_title_min_chars: int = Field(
        default=10,
        description="Số ký tự tối thiểu của thẻ title sau khi cắt hậu tố để nhận làm tên sản phẩm (ký tự)",
    )
    jina_title_min_chars: int = Field(
        default=10,
        description="Độ dài tối thiểu tiêu đề parse từ Jina Markdown (ký tự)",
    )
    jina_title_max_chars: int = Field(
        default=200,
        description="Độ dài tối đa tiêu đề parse từ Jina Markdown (ký tự)",
    )
    jina_paragraph_min_chars: int = Field(
        default=30,
        description="Độ dài tối thiểu paragraph parse từ Jina Markdown (ký tự)",
    )
    jina_paragraph_max_chars: int = Field(
        default=500,
        description="Độ dài tối đa paragraph parse từ Jina Markdown (ký tự)",
    )
    jina_url_prefix_check_chars: int = Field(
        default=20,
        description="Số ký tự đầu dòng kiểm tra tiền tố http khi lọc đoạn văn Jina (ký tự)",
    )

    model_config = {"env_prefix": "EXTRACTION_"}


class SafetyConfig(BaseSettings):
    """Cấu hình kiểm tra an toàn URL."""

    api_key: str = Field(default="", description="Google Safe Browsing API key")
    api_url: str = Field(
        default="https://safebrowsing.googleapis.com/v4/threatMatches:find",
        description="Endpoint Google Safe Browsing API v4",
    )
    client_id: str = Field(
        default="hoverai",
        description="Client ID gửi kèm request Safe Browsing",
    )
    client_version: str = Field(
        default="1.0.0",
        description="Client version gửi kèm request Safe Browsing",
    )
    threat_types: List[str] = Field(
        default=["MALWARE", "SOCIAL_ENGINEERING", "UNWANTED_SOFTWARE"],
        description="Danh sách loại mối đe dọa cần kiểm tra trên Safe Browsing",
    )
    check_timeout_seconds: float = Field(
        default=1.4, description="Timeout gọi Safe Browsing API (giây)"
    )
    cache_ttl_seconds: int = Field(default=3600, description="TTL cache URL (giây)")
    cache_maxsize: int = Field(default=1000, description="Số URL tối đa trong cache (URL)")
    anchor_text_max_chars: int = Field(
        default=500,
        description="Số ký tự tối đa anchor text nhận từ client (ký tự)",
    )

    model_config = {"env_prefix": "SAFETY_"}


class RagConfig(BaseSettings):
    """Cấu hình chunking, embedding và persistent vector store cho RAG."""

    chunk_size: int = Field(
        default=512,
        description="Số token tối đa trong mỗi chunk RAG (token)",
    )
    chunk_overlap: int = Field(
        default=51,
        description="Số token overlap giữa các chunk RAG — xấp xỉ 10% (token)",
    )
    chunk_id_hash_chars: int = Field(
        default=16,
        description="Số ký tự hex của SHA-256 dùng làm hậu tố định danh chunk (ký tự)",
    )
    top_k_results: int = Field(
        default=3,
        description="Số chunk mặc định trả về cho một truy vấn RAG (chunk)",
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
        description="Số ký tự tối đa câu hỏi semantic search (ký tự)",
    )
    context_max_chars: int = Field(
        default=12_000,
        description="Số ký tự tối đa context gửi cho Gemini trong RAG (ký tự)",
    )
    max_output_chars: int = Field(
        default=4_000,
        description="Số ký tự tối đa câu trả lời streaming RAG (ký tự)",
    )
    stream_timeout_seconds: int = Field(
        default=120,
        description="Timeout tổng cho Gemini RAG streaming (giây)",
    )

    model_config = {"env_prefix": "RAG_"}


class ServerConfig(BaseSettings):
    """Cấu hình server FastAPI."""

    host: str = Field(default="127.0.0.1", description="Địa chỉ IP bind server")
    port: int = Field(default=8000, description="Cổng lắng nghe HTTP của server")
    debug: bool = Field(default=False, description="Bật/tắt chế độ debug")

    model_config = {"env_prefix": "SERVER_"}


# ---------------------------------------------------------------------------
# Config gốc (singleton)
# ---------------------------------------------------------------------------

class AppConfig(BaseSettings):
    """Config gốc — gom tất cả nhóm con, đọc từ .env một lần duy nhất.

    Import:
        from app.config import settings
    """

    # Server & Application Metadata
    host: str = Field(default="127.0.0.1", description="Địa chỉ host của FastAPI server")
    port: int = Field(default=8000, description="Cổng HTTP của FastAPI server")
    debug: bool = Field(default=False, description="Bật/tắt chế độ debug")
    app_title: str = Field(default="HoverAI API", description="Tiêu đề OpenAPI của ứng dụng")
    app_description: str = Field(
        default="AI-powered web browsing assistant with RAG capabilities",
        description="Mô tả OpenAPI của ứng dụng",
    )
    app_version: str = Field(default="1.0.0", description="Phiên bản API hiện tại")
    service_name: str = Field(
        default="Smart Web AI Assistant API",
        description="Tên định danh dịch vụ trả về trong /api/health",
    )

    # Nested configs — khởi tạo với giá trị mặc định
    gemini: GeminiConfig = Field(default_factory=GeminiConfig)
    extraction: ExtractionConfig = Field(default_factory=ExtractionConfig)
    safety: SafetyConfig = Field(default_factory=SafetyConfig)
    rag: RagConfig = Field(default_factory=RagConfig)

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "extra": "ignore",  # bỏ qua biến .env không liên quan
    }


# Singleton — import ở mọi nơi cần config
settings = AppConfig()
