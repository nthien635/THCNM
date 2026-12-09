# NetAI - Network Assistant

## Giới thiệu

NetAI là trợ lý ảo ứng dụng mô hình ngôn ngữ lớn (LLM) hỗ trợ sinh viên chẩn đoán và hướng dẫn khắc phục sự cố mạng máy tính.

## Công nghệ sử dụng

- Python 3.11
- Qwen2.5-1.5B-Instruct
- LoRA và QLoRA NF4 4-bit
- Retrieval-Augmented Generation (RAG)
- PyTorch
- Hugging Face Transformers
- PEFT
- FastAPI
- PHP
- MySQL
- HTML, CSS, JavaScript
- XAMPP

## Chức năng chính

- Hỏi đáp kiến thức mạng máy tính.
- Chẩn đoán và hướng dẫn khắc phục sự cố mạng.
- Phân tích kết quả các lệnh mạng.
- Tính toán IPv4, IPv6 và Subnetting.
- Truy xuất cơ sở tri thức bằng RAG.
- Kiểm tra câu trả lời bằng Answer Validator.
- Quản lý ngữ cảnh hội thoại.
- Đăng ký, đăng nhập và lưu lịch sử trò chuyện.

## Quá trình phát triển mô hình

| Phiên bản | Base Model | Phương pháp |
| --- | --- | --- |
| V1 | Qwen2.5-0.5B-Instruct | LoRA |
| V2 | Qwen2.5-0.5B-Instruct | LoRA |
| V3 | Qwen2.5-0.5B-Instruct | LoRA |
| V4 | Qwen2.5-1.5B-Instruct | QLoRA NF4 |

V4 là phiên bản được lựa chọn để tích hợp vào website.

## Cấu trúc mã nguồn

- AI/rag: Hệ thống RAG phiên bản cũ.
- AI/rag_v4: Hệ thống AI phiên bản chính thức.
- AI/training: Mã nguồn huấn luyện và đánh giá mô hình.
- website: Mã nguồn giao diện và xử lý PHP.
- database: Cấu trúc cơ sở dữ liệu.
- tools: Công cụ khởi động hệ thống.

## Phạm vi repository

Repository lưu trữ mã nguồn nghiên cứu và phát triển NetAI.

Trọng số mô hình, môi trường Python, mật khẩu cơ sở dữ liệu và dữ liệu tài khoản không được đưa lên GitHub.

## Hạn chế

Mô hình vẫn có thể trả lời chưa chính xác một số kiến thức chuyên sâu. Network Tools được sử dụng để đảm bảo tính chính xác của các phép tính mạng được hỗ trợ.

## Tác giả

Nguyen Hoang Thien

## Trạng thái

NetAI V4 - Final
