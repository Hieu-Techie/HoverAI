"""Prompt templates for contextual RAG answers."""
from typing import Dict, List
from app.config import settings

def build_rag_ask_prompt(question: str, chunks: List[Dict]) -> str:
    """Build a grounded Vietnamese answer prompt from retrieved chunks."""
    context_parts = []
    context_length = 0
    for index, chunk in enumerate(chunks, start=1):
        text = str(chunk.get("text", ""))
        part = f"{text}\n"
        remaining = settings.rag.context_max_chars - context_length
        if remaining <= 0:
            break
        context_parts.append(part[:remaining])
        context_length += len(part)

    context = "\n".join(context_parts)
    return (
        "Bạn là trợ lý trả lời câu hỏi bằng tiếng Việt một cách tự nhiên và trực tiếp.\n"
        "\n"
        "QUY TẮC:\n"
        "- Trả lời thẳng vào nội dung câu hỏi, không mở đầu bằng các câu như "
        '"Dựa trên thông tin được cung cấp trong tài liệu", "Theo tài liệu" '
        "hoặc mô tả quá trình suy luận.\n"
        "- Chỉ sử dụng thông tin trong CONTEXT; không tự bịa hoặc suy đoán ngoài nguồn.\n"
        "- Nếu context không đủ để trả lời, nói ngắn gọn: "
        '"Không tìm thấy thông tin phù hợp trong tài liệu đã lưu."\n'
        "- Không dùng ký tự '*', không dùng markdown nhấn mạnh và không thêm lời dẫn thừa.\n"
        "\n"
        f"CONTEXT:\n{context}\n"
        "\n"
        f"CÂU HỎI:\n{question}\n"
        "\n"
        "CÂU TRẢ LỜI:\n"
    )
