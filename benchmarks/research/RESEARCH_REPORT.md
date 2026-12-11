# HoverAI — Research Benchmark Report

> Tài liệu này gồm **kế hoạch thực nghiệm** (mục 1–3) và **kết quả** do `benchmarks/research/run_research_benchmark.py`
> sinh tự động ở mục 4. Mỗi lần chạy sẽ ghi đè phần kết quả; dữ liệu thô nằm trong `benchmarks/research/results/`.

## 1. Câu hỏi nghiên cứu & giả thuyết

| RQ | Câu hỏi | Giả thuyết (H) | Thực nghiệm |
|----|---------|----------------|-------------|
| RQ1 | Bộ phát hiện giả mạo tên miền (FR2.2) có tổng quát hóa ngoài unit test không? | H1: tốt với typosquat/affix/subdomain-spoof; **yếu** với TLD vùng (`google.com.vn`), hậu tố `.com.vn`, tên công nghệ (`Node.js`) và link IP | E1 |
| RQ1b | Cơ chế đối chiếu Tiêu đề–Nội dung (`detect_headline_manipulation`) có phát hiện được thủ thuật cắt họ tên đánh tráo khái niệm (VD: *Hà Châu Phi* → *"cầu thủ châu Phi"*) và tin đồn thất thiệt mà không báo động giả trên bài thật về địa danh? | H1b: Baseline chỉ xét từ khóa tiêu đề bỏ sót 100% nhóm đánh tráo khái niệm và tin đồn; kết hợp phát hiện cắt họ tên + đối chiếu bác bỏ trong bài giúp nâng Recall lên 100% với FPR = 0% trên nhóm đối chứng địa danh | E1b |
| RQ2 | Chuỗi trích xuất Trafilatura→Newspaper3k có bền khi cấu trúc HTML thay đổi? | H2: Trafilatura vượt baseline trên template ngữ nghĩa nhưng giảm trên `div soup`; chế độ precision đánh đổi recall | E2 |
| RQ3 | Chunk size, loại retriever (BM25/dense/hybrid) và model embedding ảnh hưởng thế nào tới truy xuất, đặc biệt tiếng Việt và truy vấn chéo ngôn ngữ? | H3: `all-MiniLM-L6-v2` (tiếng Anh) kém trên tiếng Việt/cross-lingual; model đa ngữ và hybrid cải thiện; chunk nhỏ tăng độ chính xác nhưng giảm answer coverage | E3 |
| RQ4 | Kết quả truy xuất chính xác có giữ nguyên trên đường chạy production (ChromaDB HNSW)? | H4: top-1/top-3 trùng 100% ở quy mô nhỏ | E4 |
| RQ5 | Tóm tắt của Gemini có trung thực (không bịa số liệu) và tốt hơn baseline trích xuất? | H5: vượt Lead-N về ROUGE/judge; tỷ lệ số liệu không có trong nguồn thấp | E5 (`--llm`) |
| RQ6 | RAG cải thiện bao nhiêu so với closed-book, còn cách oracle bao xa, và truy xuất giới hạn sinh ra sao? | H6: closed-book ≈ 0 (thực thể hư cấu); RAG < oracle; accuracy phụ thuộc mạnh vào việc context chứa đáp án | E6 (`--llm`) |

## 2. Phương pháp

- **Dataset tái lập** (`benchmarks/research/datasets/`): `corpus.json` (8 bài vi/en hư cấu, 24 truy vấn + 6 truy vấn chéo ngôn ngữ, 12 đoạn nhiễu, tóm tắt tham chiếu) và `phishing.json` (~90 cặp có nhãn, 14 danh mục + 1 nhóm ngoài phạm vi) và `clickbait.json` (36 bài tiếng Việt). Hash SHA-256 của dataset được ghi vào kết quả.
- **Thực thể hư cấu** để loại trừ việc LLM/embedding "biết sẵn" đáp án.
- **Baseline & ablation**: phishing (exact-host, substring, naive eTLD+1, bỏ alias map); extraction (body text, all-`<p>`, Trafilatura recall mode); retrieval (BM25, dense, hybrid RRF); RAG (closed-book, oracle context); tóm tắt (Lead-N).
- **Thống kê**: bootstrap percentile 95% (B mặc định 2000, seed cố định), paired bootstrap cho hiệu hai hệ thống, McNemar exact cho dữ liệu nhị phân. Không dùng giả định phân phối chuẩn.
- **Độ đo**: Precision/Recall/F1/FPR; Token-F1 + contamination; Hit@k, MRR@10, nDCG@10 (relevance nhị phân theo đáp án); ROUGE-1/2/L, numeric recall, unsupported-number rate, LLM-judge (faithfulness/coverage/fluency); accuracy theo khớp số.

## 3. Mối đe dọa tới tính hợp lệ (Threats to validity)

- **Quy mô nhỏ**: ~30 truy vấn retrieval, 8 bài, ~90 URL → khoảng tin cậy rộng; kết luận mang tính chỉ báo, không phải tuyên bố tổng quát.
- **Dữ liệu tổng hợp**: HTML do template sinh ra chưa bao quát web thật; bài hư cấu ngắn (~100 từ) nên với chunk 512 mỗi bài chỉ có 1 chunk → ablation chunk nhỏ mới phản ánh truy xuất mức đoạn.
- **LLM-as-judge**: dùng cùng họ model với hệ thống nên có thể thiên vị (self-preference); nên đối chiếu thêm bằng `--judge-model` khác và chấm tay một mẫu.
- **Số lần lặp LLM thấp** (mặc định 2) do giới hạn quota; phương sai sinh chưa được ước lượng đầy đủ.
- **Đo độ trễ** phụ thuộc máy; chỉ so sánh tương đối trong cùng một lần chạy.
- **Rò rỉ nhãn**: ranh giới câu hỏi/đáp án do tác giả viết cùng lúc với bài; nên bổ sung truy vấn do người khác viết.

## 4. Kết quả thực nghiệm (tự động sinh)

**Lần chạy:** `2026-11-19T12:45:38` · `main@f197ddf` · Python `3.11.1` · Windows 10 (AMD64) · seed `42` · bootstrap B=`2000`

**Phiên bản thư viện:** numpy 1.26.4, trafilatura 1.6.1, newspaper3k 0.2.8, beautifulsoup4 4.15.0, chromadb 0.4.17, sentence-transformers 5.7.0, torch 2.13.0, google-genai 2.23.0, fastapi 0.104.1

**Hash dataset:** `clickbait.json`=9ae0a6946bff, `corpus.json`=0a742bfafc4b, `phishing.json`=edd68ba0fa4b

**Mặc định hệ thống:** embedding_model=`all-MiniLM-L6-v2`, chunk_size=`512`, chunk_overlap=`51`, top_k=`3`, gemini_model=`gemini-3.5-flash-lite`

# Kết quả

Lần chạy `2026-11-19T12:45:38` · `main@f197ddf` · seed 42 · bootstrap B=2000

## E1 — Anti-phishing (FR2.2) trên dataset có nhãn

Dataset: **89** cặp (href, anchor): 43 lừa đảo / 46 hợp lệ, 15 danh mục. Tất cả baseline dùng chung cổng lọc 'anchor có dạng tên miền' của hệ thống để so sánh công bằng.

**Phạm vi đánh giá: toàn bộ** (n = 89)

| Hệ thống | TP | FP | FN | TN | Precision (95% CI) | Recall (95% CI) | F1 (95% CI) | FPR (95% CI) |
|---|---|---|---|---|---|---|---|---|
| B1 exact-host | 37 | 26 | 6 | 20 | 0.59 [0.46, 0.71] | 0.86 [0.75, 0.95] | 0.70 [0.59, 0.79] | 0.57 [0.42, 0.71] |
| B2 substring | 29 | 15 | 14 | 31 | 0.66 [0.51, 0.79] | 0.67 [0.53, 0.82] | 0.67 [0.54, 0.78] | 0.33 [0.20, 0.47] |
| B3 naive eTLD+1 | 33 | 18 | 10 | 28 | 0.65 [0.51, 0.78] | 0.77 [0.63, 0.89] | 0.70 [0.59, 0.80] | 0.39 [0.25, 0.53] |
| HoverAI (no alias map) | 33 | 18 | 10 | 28 | 0.65 [0.51, 0.78] | 0.77 [0.64, 0.89] | 0.70 [0.59, 0.80] | 0.39 [0.24, 0.54] |
| HoverAI (production) | 33 | 11 | 10 | 35 | 0.75 [0.62, 0.88] | 0.77 [0.63, 0.89] | 0.76 [0.65, 0.85] | 0.24 [0.12, 0.36] |

**Phạm vi đánh giá: in-scope (bỏ nhóm ngoài phạm vi thiết kế)** (n = 83)

| Hệ thống | TP | FP | FN | TN | Precision (95% CI) | Recall (95% CI) | F1 (95% CI) | FPR (95% CI) |
|---|---|---|---|---|---|---|---|---|
| B1 exact-host | 37 | 26 | 0 | 20 | 0.59 [0.46, 0.70] | 1.00 [1.00, 1.00] | 0.74 [0.63, 0.83] | 0.57 [0.42, 0.71] |
| B2 substring | 29 | 15 | 8 | 31 | 0.66 [0.51, 0.79] | 0.78 [0.64, 0.91] | 0.72 [0.59, 0.82] | 0.33 [0.20, 0.47] |
| B3 naive eTLD+1 | 33 | 18 | 4 | 28 | 0.65 [0.51, 0.77] | 0.89 [0.78, 0.98] | 0.75 [0.63, 0.84] | 0.39 [0.27, 0.54] |
| HoverAI (no alias map) | 33 | 18 | 4 | 28 | 0.65 [0.52, 0.78] | 0.89 [0.78, 0.97] | 0.75 [0.64, 0.84] | 0.39 [0.24, 0.53] |
| HoverAI (production) | 33 | 11 | 4 | 35 | 0.75 [0.62, 0.87] | 0.89 [0.77, 0.97] | 0.81 [0.71, 0.90] | 0.24 [0.12, 0.37] |

**Chính xác theo danh mục** (đúng / tổng)

| Danh mục | Loại | n | B1 exact-host | B2 substring | B3 naive eTLD+1 | HoverAI (no alias map) | HoverAI (production) |
|---|---|---|---|---|---|---|---|
| benign_alias | hợp lệ | 7 | 0/7 | 0/7 | 0/7 | 0/7 | 7/7 |
| benign_exact | hợp lệ | 8 | 8/8 | 8/8 | 8/8 | 8/8 | 8/8 |
| benign_multipart | hợp lệ | 4 | 2/4 | 4/4 | 4/4 | 4/4 | 4/4 |
| benign_subdomain | hợp lệ | 6 | 0/6 | 6/6 | 6/6 | 6/6 | 6/6 |
| benign_text | hợp lệ | 10 | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 |
| hard_neg_regional_tld | hợp lệ | 5 | 0/5 | 3/5 | 0/5 | 0/5 | 0/5 |
| hard_neg_tech_name | hợp lệ | 6 | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 |
| phish_affix | phishing | 6 | 6/6 | 4/6 | 6/6 | 6/6 | 6/6 |
| phish_ip_href | phishing | 3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 |
| phish_no_domain_anchor | phishing | 6 | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 |
| phish_scheme_anchor | phishing | 4 | 4/4 | 4/4 | 4/4 | 4/4 | 4/4 |
| phish_subdomain_spoof | phishing | 6 | 6/6 | 0/6 | 6/6 | 6/6 | 6/6 |
| phish_tld_swap | phishing | 4 | 4/4 | 4/4 | 4/4 | 4/4 | 4/4 |
| phish_typosquat | phishing | 10 | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 |
| phish_vn_suffix | phishing | 4 | 4/4 | 4/4 | 0/4 | 0/4 | 0/4 |

**Kiểm định McNemar exact (HoverAI production vs baseline, trên đúng/sai từng mẫu)**

| So sánh với | HoverAI đúng/baseline sai | HoverAI sai/baseline đúng | p (2 phía) | α = 0.05 |
|---|---|---|---|---|
| B1 exact-host | 15 | 4 | 0.0192 | có ý nghĩa |
| B2 substring | 15 | 7 | 0.1338 | không có ý nghĩa |
| B3 naive eTLD+1 | 7 | 0 | 0.0156 | có ý nghĩa |
| HoverAI (no alias map) | 7 | 0 | 0.0156 | có ý nghĩa |

**Phân tích lỗi của HoverAI (production)**

- False Positive (11): `Node.js` → `https://nodejs.org/` (hard_neg_tech_name); `Vue.js` → `https://vuejs.org/` (hard_neg_tech_name); `ASP.NET` → `https://dotnet.microsoft.com/apps/aspnet` (hard_neg_tech_name); `Next.js` → `https://nextjs.org/` (hard_neg_tech_name); `Chart.js` → `https://www.chartjs.org/` (hard_neg_tech_name); `D3.js` → `https://d3js.org/` (hard_neg_tech_name); `google.com` → `https://www.google.com.vn/search` (hard_neg_regional_tld); `amazon.com` → `https://www.amazon.co.jp/dp/1` (hard_neg_regional_tld); `google.com` → `https://www.google.co.uk/` (hard_neg_regional_tld); `ebay.com` → `https://www.ebay.com.au/itm/1` (hard_neg_regional_tld); `samsung.com` → `https://www.samsung.com.vn/` (hard_neg_regional_tld)
- False Negative (10): `vietcombank.com.vn` → `https://vietcombank-secure.com.vn/` (phish_vn_suffix); `tpbank.com.vn` → `https://tpbank-verify.com.vn/` (phish_vn_suffix); `mbbank.com.vn` → `https://evil.com.vn/login` (phish_vn_suffix); `shopee.com.vn` → `https://shopee-sale.com.vn/` (phish_vn_suffix); `Xác minh tài khoản ngay` → `https://secure-login.xyz/verify` (phish_no_domain_anchor); `Verify your account` → `https://paypa1-login.com/` (phish_no_domain_anchor); `Nhận quà miễn phí` → `https://free-gift.top/` (phish_no_domain_anchor); `Cập nhật thông tin` → `https://bank-otp.net/` (phish_no_domain_anchor); `Click here to continue` → `https://evil.org/x` (phish_no_domain_anchor); `Visit paypal.com now` → `http://phish.example/` (phish_no_domain_anchor)

## E1b — Nhận diện Giật tít, Tin đồn thất thiệt & Đánh tráo khái niệm (FR3.1)

Dataset: **36** bài viết tiếng Việt (24 giật tít/đánh tráo khái niệm, 12 bài trung thực/đối chứng) chia thành 5 nhóm: `concept_swap_name` (cắt họ tên riêng, VD *'Cầu thủ châu Phi'* vs *Hà Châu Phi*), `debunked_rumor` (tin đồn thất thiệt bị bác bỏ trong bài), `sensational_clickbait` (ngôn từ cảm xúc mạnh), `authentic_news` (báo chính thống) và `hard_negative_geographic` (bài thật về châu Phi/Thái Lan/châu Âu).

| Hệ thống | TP | FP | FN | TN | Precision (95% CI) | Recall (95% CI) | F1 (95% CI) | FPR (95% CI) |
|---|---|---|---|---|---|---|---|---|
| B1 title-buzzword only | 8 | 0 | 16 | 12 | 1.00 [1.00, 1.00] | 0.33 [0.15, 0.54] | 0.50 [0.27, 0.70] | 0.00 [0.00, 0.00] |
| Ablation: no concept-swap | 16 | 0 | 8 | 12 | 1.00 [1.00, 1.00] | 0.67 [0.48, 0.85] | 0.80 [0.65, 0.92] | 0.00 [0.00, 0.00] |
| Ablation: no rumor-debunk | 16 | 0 | 8 | 12 | 1.00 [1.00, 1.00] | 0.67 [0.46, 0.84] | 0.80 [0.63, 0.91] | 0.00 [0.00, 0.00] |
| HoverAI (production) | 24 | 0 | 0 | 12 | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] |

**Độ chính xác theo danh mục** (đúng / tổng)

| Danh mục | Nhãn | n | B1 title-buzzword only | Ablation: no concept-swap | Ablation: no rumor-debunk | HoverAI (production) |
|---|---|---|---|---|---|---|
| authentic_news | trung thực | 8 | 8/8 | 8/8 | 8/8 | 8/8 |
| concept_swap_name | clickbait | 8 | 0/8 | 0/8 | 8/8 | 8/8 |
| debunked_rumor | clickbait | 8 | 0/8 | 8/8 | 0/8 | 8/8 |
| hard_negative_geographic | trung thực | 4 | 4/4 | 4/4 | 4/4 | 4/4 |
| sensational_clickbait | clickbait | 8 | 8/8 | 8/8 | 8/8 | 8/8 |

**Kiểm định McNemar exact (HoverAI production vs baseline/ablation)**

| So sánh với | HoverAI đúng/baseline sai | HoverAI sai/baseline đúng | p (2 phía) | α = 0.05 |
|---|---|---|---|---|
| B1 title-buzzword only | 16 | 0 | 0.0000 | có ý nghĩa |
| Ablation: no concept-swap | 8 | 0 | 0.0078 | có ý nghĩa |
| Ablation: no rumor-debunk | 8 | 0 | 0.0078 | có ý nghĩa |


## E2 — Content extraction (FR3.1) trên trang HTML tổng hợp có boilerplate

Dataset: **72** trang = 8 bài × 3 template × 3 biến thể boilerplate (menu, sidebar, cookie banner, quảng cáo, bình luận, footer). Gold = các đoạn văn của bài. Độ đo: Token-F1 (multiset, kiểu SQuAD); contamination = tỷ lệ câu boilerplate lọt vào output.

**Kết quả tổng hợp** (trung bình trên mọi trang; F1 kèm 95% CI)

| Hệ thống | Token-F1 (95% CI) | Precision | Recall | Contamination | Empty rate | Median ms/trang |
|---|---|---|---|---|---|---|
| B1 body text | 0.543 [0.523, 0.563] | 0.378 | 1.000 | 1.000 | 0.000 | 0.95 |
| B2 all <p> | 0.359 [0.301, 0.423] | 0.249 | 0.667 | 0.667 | 0.333 | 0.95 |
| Trafilatura (production, precision) | 0.967 [0.965, 0.970] | 0.937 | 1.000 | 0.000 | 0.000 | 17.72 |
| Trafilatura (favor_recall) [ablation] | 0.967 [0.965, 0.970] | 0.937 | 1.000 | 0.000 | 0.000 | 3.48 |
| Newspaper3k (production fallback) | 0.936 [0.921, 0.949] | 0.885 | 1.000 | 0.035 | 0.000 | 8.06 |

**Token-F1 theo template** (độ bền khi cấu trúc HTML thay đổi)

| Hệ thống | T1_semantic | T2_div_soup | T3_heavy_boilerplate |
|---|---|---|---|
| B1 body text | 0.594 | 0.599 | 0.436 |
| B2 all <p> | 0.622 | 0.000 | 0.453 |
| Trafilatura (production, precision) | 0.970 | 0.966 | 0.966 |
| Trafilatura (favor_recall) [ablation] | 0.970 | 0.966 | 0.966 |
| Newspaper3k (production fallback) | 0.966 | 0.966 | 0.875 |

**Kiểm định cặp trên F1 từng trang (so với `Trafilatura (production, precision)`)**

| So với | ΔF1 (production − khác) | 95% CI | p | α = 0.05 |
|---|---|---|---|---|
| B1 body text | +0.425 | [+0.404, +0.446] | <0.0005 | có ý nghĩa |
| B2 all <p> | +0.609 | [+0.550, +0.671] | <0.0005 | có ý nghĩa |
| Trafilatura (favor_recall) [ablation] | +0.000 | [+0.000, +0.000] | 1.0000 | không có ý nghĩa |
| Newspaper3k (production fallback) | +0.031 | [+0.019, +0.046] | <0.0005 | có ý nghĩa |

## E3 — Semantic retrieval (FR4.1/FR4.2): lexical vs dense vs hybrid

Corpus: **8** bài (4 vi + 4 en, thực thể hư cấu để tránh rò rỉ kiến thức tiền huấn luyện) + **12** đoạn nhiễu song ngữ. **30** truy vấn (16 lexical, 8 paraphrase, 6 cross-lingual). Một chunk là *liên quan* nếu chứa đáp án (so khớp chuẩn hóa). Cửa sổ chunk dùng overlap 10% như hệ thống.

- Dense model `all-MiniLM-L6-v2`: nạp thành công (19997 ms) — **model mặc định của hệ thống**
- Dense model `paraphrase-multilingual-MiniLM-L12-v2`: **không khả dụng** (OSError: We couldn't connect to 'https://huggingface.co' to load the files, and couldn't find them in the cached files.
Check your internet connectio)

**Độ phủ đáp án theo chunk size** (tỷ lệ truy vấn có ít nhất 1 chunk chứa trọn đáp án; còn lại bị cắt ngang ranh giới chunk -> tính là hụt)

| Chunk size (token) | Số chunk | Answer coverage |
|---|---|---|
| 24 | 70 | 0.867 |
| 48 | 38 | 1.000 |
| 96 | 27 | 1.000 |
| 192 | 20 | 1.000 |
| 512 | 20 | 1.000 |

### Toàn corpus (không giới hạn URL) — kịch bản khó

| Chunk | Hệ thống | Hit@1 | Hit@3 | Hit@5 | MRR@10 (95% CI) | nDCG@10 |
|---|---|---|---|---|---|---|
| 24 | BM25 | 0.533 | 0.700 | 0.733 | 0.618 [0.468, 0.769] | 0.652 |
| 24 | Dense[all-MiniLM-L6-v2] | 0.367 | 0.533 | 0.567 | 0.452 [0.294, 0.619] | 0.479 |
| 24 | Hybrid[all-MiniLM-L6-v2] | 0.333 | 0.567 | 0.633 | 0.464 [0.320, 0.614] | 0.508 |
| 48 | BM25 | 0.733 | 0.867 | 0.900 | 0.811 [0.685, 0.917] | 0.836 |
| 48 | Dense[all-MiniLM-L6-v2] | 0.533 | 0.700 | 0.733 | 0.634 [0.484, 0.783] | 0.677 |
| 48 | Hybrid[all-MiniLM-L6-v2] | 0.600 | 0.800 | 0.833 | 0.706 [0.564, 0.842] | 0.748 |
| 96 | BM25 | 0.800 | 0.867 | 0.867 | 0.837 [0.702, 0.949] | 0.859 |
| 96 | Dense[all-MiniLM-L6-v2] | 0.667 | 0.767 | 0.800 | 0.722 [0.578, 0.855] | 0.752 |
| 96 | Hybrid[all-MiniLM-L6-v2] | 0.800 | 0.833 | 0.833 | 0.824 [0.687, 0.950] | 0.841 |
| 192 | BM25 | 0.800 | 0.867 | 0.867 | 0.842 [0.720, 0.948] | 0.871 |
| 192 | Dense[all-MiniLM-L6-v2] | 0.633 | 0.733 | 0.833 | 0.694 [0.533, 0.833] | 0.735 |
| 192 | Hybrid[all-MiniLM-L6-v2] | 0.733 | 0.833 | 0.833 | 0.796 [0.659, 0.912] | 0.828 |
| 512 | BM25 | 0.800 | 0.867 | 0.867 | 0.842 [0.720, 0.944] | 0.871 |
| 512 | Dense[all-MiniLM-L6-v2] (production) | 0.633 | 0.733 | 0.833 | 0.694 [0.542, 0.833] | 0.735 |
| 512 | Hybrid[all-MiniLM-L6-v2] | 0.733 | 0.833 | 0.833 | 0.796 [0.652, 0.917] | 0.828 |

### Giới hạn trong tài liệu hiện tại (như extension gọi với `url`) — kịch bản sản phẩm

| Chunk | Hệ thống | Hit@1 | Hit@3 | Hit@5 | MRR@10 (95% CI) | nDCG@10 |
|---|---|---|---|---|---|---|
| 24 | BM25 | 0.633 | 0.833 | 0.867 | 0.740 [0.600, 0.867] | 0.772 |
| 24 | Dense[all-MiniLM-L6-v2] | 0.500 | 0.733 | 0.867 | 0.623 [0.477, 0.766] | 0.675 |
| 24 | Hybrid[all-MiniLM-L6-v2] | 0.467 | 0.833 | 0.867 | 0.646 [0.512, 0.773] | 0.700 |
| 48 | BM25 | 0.900 | 1.000 | 1.000 | 0.950 [0.900, 1.000] | 0.960 |
| 48 | Dense[all-MiniLM-L6-v2] | 0.733 | 1.000 | 1.000 | 0.856 [0.761, 0.933] | 0.890 |
| 48 | Hybrid[all-MiniLM-L6-v2] | 0.800 | 1.000 | 1.000 | 0.900 [0.833, 0.967] | 0.926 |
| 96 | BM25 | 1.000 | 1.000 | 1.000 | 1.000 [1.000, 1.000] | 1.000 |
| 96 | Dense[all-MiniLM-L6-v2] | 0.867 | 1.000 | 1.000 | 0.933 [0.867, 0.983] | 0.951 |
| 96 | Hybrid[all-MiniLM-L6-v2] | 1.000 | 1.000 | 1.000 | 1.000 [1.000, 1.000] | 1.000 |
| 192 | BM25 | 1.000 | 1.000 | 1.000 | 1.000 [1.000, 1.000] | 1.000 |
| 192 | Dense[all-MiniLM-L6-v2] | 1.000 | 1.000 | 1.000 | 1.000 [1.000, 1.000] | 1.000 |
| 192 | Hybrid[all-MiniLM-L6-v2] | 1.000 | 1.000 | 1.000 | 1.000 [1.000, 1.000] | 1.000 |
| 512 | BM25 | 1.000 | 1.000 | 1.000 | 1.000 [1.000, 1.000] | 1.000 |
| 512 | Dense[all-MiniLM-L6-v2] (production) | 1.000 | 1.000 | 1.000 | 1.000 [1.000, 1.000] | 1.000 |
| 512 | Hybrid[all-MiniLM-L6-v2] | 1.000 | 1.000 | 1.000 | 1.000 [1.000, 1.000] | 1.000 |

### Phân tích theo loại truy vấn và ngôn ngữ (global, chunk = 96) — MRR@10

| Nhóm | BM25 | Dense[all-MiniLM-L6-v2] | Hybrid[all-MiniLM-L6-v2] |
|---|---|---|---|
| lexical (n=16) | 1.000 | 0.927 | 1.000 |
| paraphrase (n=8) | 1.000 | 0.817 | 0.938 |
| cross-lingual (n=6) | 0.184 | 0.048 | 0.204 |
| tài liệu vi (n=14) | 0.893 | 0.725 | 0.901 |
| tài liệu en (n=16) | 0.788 | 0.719 | 0.757 |

### Kiểm định cặp (global, chunk = 96) — ΔRR so với BM25

| Hệ thống − BM25 | ΔMRR | 95% CI | p | α = 0.05 |
|---|---|---|---|---|
| Dense[all-MiniLM-L6-v2] | -0.115 | [-0.200, -0.034] | 0.0020 | có ý nghĩa |
| Hybrid[all-MiniLM-L6-v2] | -0.013 | [-0.064, +0.040] | 0.6020 | không có ý nghĩa |

**Chi phí tính toán (máy hiện tại)**

| Model | Encode truy vấn (ms/câu) | Encode chunk (chunk/s, size=96) |
|---|---|---|
| all-MiniLM-L6-v2 | 28.2 | 23.8 |

## E4 — Production parity: ChromaDB (HNSW) so với cosine chính xác

| Chỉ số | Giá trị |
|---|---|
| Số chunk trong ChromaDB | 20 |
| Top-1 trùng khớp với cosine chính xác | 30/30 (100.0%) |
| Tập top-3 trùng khớp | 30/30 (100.0%) |
| Median độ trễ query ChromaDB (ms) | 1.86 |

Kết luận: nếu tỷ lệ trùng khớp = 100% thì số liệu truy xuất của E3 chuyển giao nguyên vẹn sang đường chạy production (ChromaDB).

## E5 — Summarization quality & faithfulness (Gemini thật)

Hệ thống: prompt `build_article_summary_prompt` + `call_llm_sync` + `parse_title_and_bullets` (đúng chuỗi của `summarize_article`, chạy đồng bộ). Baseline: **Lead-N** (N từ đầu bài, N = độ dài tóm tắt tham chiếu). Mỗi bài sinh 2 lần. Tham chiếu: tóm tắt tiếng Việt viết tay. Judge: Gemini chấm không cần tham chiếu (1–5) theo faithfulness/coverage/fluency.

| Hệ thống | ROUGE-1 F1 | ROUGE-2 F1 | ROUGE-L F1 | Numeric recall | Unsupported-number rate | Compression |
|---|---|---|---|---|---|---|
| Gemini (production prompt) | 0.643 [0.608, 0.678] | 0.438 [0.393, 0.484] | 0.585 [0.540, 0.628] | 0.898 [0.826, 0.960] | 0.043 [0.009, 0.084] | 0.82 |
| Lead-N baseline | 0.315 [0.163, 0.462] | 0.196 [0.072, 0.328] | 0.297 [0.148, 0.446] | 0.713 [0.600, 0.830] | 0.000 [0.000, 0.000] | 0.59 |

Paired bootstrap (theo bài, n=8): ΔROUGE-L (Gemini − Lead-N) = +0.289, 95% CI [+0.166, +0.404], p = <0.0005

| LLM-judge (1–5) | Faithfulness | Coverage | Fluency | n chấm |
|---|---|---|---|---|
| llm | 5.00 [5.00, 5.00] | 4.67 [4.40, 4.87] | 5.00 [5.00, 5.00] | 15 |
| lead | 5.00 [5.00, 5.00] | 3.62 [3.12, 4.12] | 3.75 [3.25, 4.50] | 8 |

- Tỷ lệ lỗi định dạng/không parse được của hệ thống: 0.0%; judge không parse được: 1
- Độ nhất quán giữa 2 lần sinh (ROUGE-1): 0.793
- Median độ trễ Gemini: 3031 ms

## E6 — RAG end-to-end: closed-book vs RAG vs oracle-context (Gemini thật)

24 truy vấn có đáp án số/cụm từ rõ ràng (bỏ nhóm cross-lingual vì đáp án bằng ngôn ngữ khác). Đúng nếu mọi số trong đáp án chuẩn xuất hiện trong câu trả lời (hoặc cụm từ chuẩn hóa nếu không có số). Prompt RAG = `build_rag_ask_prompt` của hệ thống. Thực thể là hư cấu nên closed-book phải thất bại — đây là nhóm đối chứng.

| Điều kiện | Accuracy (95% CI) | Từ chối trả lời |
|---|---|---|
| closed_book | 0.083 [0.000, 0.208] | 0/24 |
| rag_top3 (production) | 0.917 [0.792, 1.000] | 0/24 |
| oracle_context | 0.875 [0.708, 1.000] | 0/24 |

- McNemar rag_top3 (production) vs closed_book: 20 đúng-hơn / 0 kém-hơn, p = 0.0000
- McNemar oracle_context vs rag_top3 (production): 1 đúng-hơn / 2 kém-hơn, p = 1.0000
- Accuracy RAG khi context đã chứa đáp án: 0.917 (n=24); khi context KHÔNG chứa đáp án: 0.000 (n=0) -> độ phủ truy xuất là cận trên của chất lượng sinh.

_Đã dùng 112/150 lời gọi Gemini._

_Tổng thời gian thực nghiệm: 662.4s_
