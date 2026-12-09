
import time
import torch

from pathlib import Path

from transformers import (
    AutoTokenizer,
    AutoModelForCausalLM,
    BitsAndBytesConfig
)

from peft import PeftModel

from retriever import KnowledgeRetriever
from answer_validator import AnswerValidator
from network_tool_router import route


# =====================================
# 1. CONFIGURATION
# =====================================

BASE_DIR = Path(__file__).resolve().parent.parent

BASE_MODEL_PATH = (
    BASE_DIR
    / "model"
    / "Qwen2.5-1.5B-Instruct"
)

LORA_MODEL_PATH = (
    BASE_DIR
    / "model"
    / "NetAI-QLoRA-1.5B-v4"
)

TOP_K = 3

MIN_SCORE = 0.08

MAX_NEW_TOKENS = 256

MAX_INPUT_TOKENS = 2048

MAX_HISTORY_TURNS = 3

DEVICE = (
    "cuda"
    if torch.cuda.is_available()
    else "cpu"
)


# =====================================
# 2. SYSTEM PROMPT
# =====================================

SYSTEM_PROMPT = """
Bạn là NetAI, trợ lý ảo chuyên hỗ trợ sinh viên
chẩn đoán và khắc phục sự cố mạng máy tính.

Nguyên tắc trả lời:

1. Trả lời hoàn toàn bằng tiếng Việt.
2. Ưu tiên kiến thức tham chiếu được cung cấp.
3. Trả lời đúng trọng tâm câu hỏi.
4. Trình bày rõ ràng, ngắn gọn và chính xác.
5. Không tự bịa câu lệnh hoặc kết quả kiểm tra.
6. Không giả định người dùng đã thực hiện
   thao tác nếu chưa có xác nhận.
7. Không lặp lại bước kiểm tra đã hoàn thành.
8. Ưu tiên các thao tác kiểm tra an toàn.
9. Không yêu cầu tắt toàn bộ tường lửa
   hoặc phần mềm bảo vệ máy tính.
10. Nếu chưa đủ thông tin, hãy hỏi thêm.
11. Địa chỉ IP trong tài liệu tham chiếu
    chỉ là ví dụ nếu chưa được xác nhận.
12. Không khẳng định đã trực tiếp kiểm tra
    hoặc sửa lỗi trên máy người dùng.
13. Khi câu hỏi yêu cầu câu lệnh,
    ưu tiên sử dụng đúng câu lệnh tham chiếu.
14. Không đề xuất thao tác không liên quan.
15. Phân biệt nguyên nhân có thể xảy ra
    với nguyên nhân đã được xác nhận.

Chỉ sử dụng kiến thức tham chiếu phù hợp
với câu hỏi hiện tại.
""".strip()


# =====================================
# 3. NETAI RAG CHAT CLASS
# =====================================

class NetAIRAGChat:

    def __init__(self):

        print("=" * 60)
        print("NETAI - LORA + RAG + VALIDATION")
        print("=" * 60)

        print("Device:", DEVICE)

        if DEVICE == "cuda":

            print(
                "GPU:",
                torch.cuda.get_device_name(0)
            )

        if not BASE_MODEL_PATH.exists():

            raise FileNotFoundError(
                BASE_MODEL_PATH
            )

        if not LORA_MODEL_PATH.exists():

            raise FileNotFoundError(
                LORA_MODEL_PATH
            )

        # Load knowledge retriever

        print("\nLoading RAG knowledge...")

        self.retriever = KnowledgeRetriever()

        # Load answer validator

        print("\nLoading Answer Validator...")

        self.validator = AnswerValidator()

        # Load tokenizer

        print("\nLoading tokenizer...")

        self.tokenizer = (
            AutoTokenizer.from_pretrained(
                str(BASE_MODEL_PATH),
                local_files_only=True
            )
        )

        if self.tokenizer.pad_token_id is None:

            self.tokenizer.pad_token = (
                self.tokenizer.eos_token
            )

        if DEVICE != "cuda":
            raise RuntimeError("NetAI V4 NF4 requires CUDA")

        dtype = (
            torch.bfloat16
            if torch.cuda.is_bf16_supported()
            else torch.float16
        )
        quantization = BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_use_double_quant=True,
            bnb_4bit_compute_dtype=dtype
        )

        # Load base model

        print("\nLoading base model...")

        base_model = (
            AutoModelForCausalLM.from_pretrained(

                str(BASE_MODEL_PATH),

                torch_dtype=dtype,
                quantization_config=quantization,
                device_map={"": 0},
                low_cpu_mem_usage=True,

                local_files_only=True
            )
        )

        if not base_model.is_loaded_in_4bit:
            raise RuntimeError("NF4 model loading failed")
        print("Loaded in 4-bit:", base_model.is_loaded_in_4bit)

        # Load LoRA adapter

        print("\nLoading NetAI-QLoRA-1.5B-v4...")

        self.model = PeftModel.from_pretrained(

            base_model,

            str(LORA_MODEL_PATH),

            is_trainable=False,

            local_files_only=True
        )

        self.model.eval()

        # Conversation history

        self.history = []

        # System modes

        self.rag_enabled = True

        self.validation_enabled = True

        print("\nModel loaded successfully.")

        print("RAG: Enabled")

        print("Answer Validation: Enabled")

        print("=" * 60)


    # =================================
    # 4. RETRIEVE KNOWLEDGE
    # =================================

    def retrieve_knowledge(self, question):

        if not self.rag_enabled:

            return []

        search_question = question

        followup_phrases = [

            "vẫn lỗi",
            "vẫn không",
            "đã thử",
            "đã kiểm tra",
            "tiếp theo",
            "làm gì nữa",
            "thành công rồi",
            "không được"
        ]

        if len(self.history) >= 2:

            is_followup = any(

                phrase in question.lower()

                for phrase in followup_phrases
            )

            if is_followup:

                previous_question = (
                    self.history[-2]["content"]
                )

                search_question = (

                    previous_question

                    + " "

                    + question
                )

        return self.retriever.search(

            search_question,

            top_k=TOP_K,

            min_score=MIN_SCORE
        )


    # =================================
    # 5. BUILD KNOWLEDGE CONTEXT
    # =================================

    def build_context(self, results):

        contexts = []

        for item in results:

            commands = (

                "; ".join(item["commands"])

                if item["commands"]

                else "Không có"
            )

            context = (

                f"[{item['id']}] "

                f"{item['title']}\n"

                f"Kiến thức: "

                f"{item['content']}\n"

                f"Câu lệnh tham chiếu: "

                f"{commands}"
            )

            contexts.append(context)

        return "\n\n".join(contexts)


    # =================================
    # 6. BUILD MESSAGES
    # =================================

    def build_messages(
        self,
        question,
        results,
        history
    ):

        system_content = SYSTEM_PROMPT

        if results:

            context = self.build_context(
                results
            )

            system_content += (

                "\n\nKIẾN THỨC THAM CHIẾU:\n"

                + context
            )

        elif self.rag_enabled:

            system_content += (

                "\n\nKhông tìm thấy kiến thức "

                "tham chiếu đủ liên quan. "

                "Không bịa đặt thông tin."
            )

        messages = [

            {
                "role": "system",
                "content": system_content
            }
        ]

        messages.extend(history)

        messages.append({

            "role": "user",

            "content": question
        })

        return messages


    # =================================
    # 7. PREPARE MODEL INPUT
    # =================================

    def prepare_input(
        self,
        question,
        results
    ):

        history = list(

            self.history[
                -(MAX_HISTORY_TURNS * 2):
            ]
        )

        selected_results = list(results)

        while True:

            messages = self.build_messages(

                question,

                selected_results,

                history
            )

            prompt = (
                self.tokenizer.apply_chat_template(

                    messages,

                    tokenize=False,

                    add_generation_prompt=True
                )
            )

            inputs = self.tokenizer(

                prompt,

                return_tensors="pt",

                add_special_tokens=False
            )

            input_length = (
                inputs["input_ids"].shape[1]
            )

            if input_length <= MAX_INPUT_TOKENS:

                return (

                    inputs.to(DEVICE),

                    selected_results
                )

            # Remove oldest conversation pair

            if len(history) >= 2:

                history = history[2:]

            # Remove lowest-ranked knowledge

            elif selected_results:

                selected_results.pop()

            else:

                raise ValueError(

                    "Câu hỏi quá dài. "

                    "Vui lòng rút gọn nội dung."
                )


    # =================================
    # 8. GENERATE AND VALIDATE ANSWER
    # =================================

    @torch.inference_mode()
    def answer(self, question):

        question = question.strip()

        if not question:

            raise ValueError(
                "Câu hỏi không được để trống."
            )

        start_time = time.perf_counter()

        tool = route(question)
        if tool is not None:
            name, answer = tool
            self.history.extend([
                {"role": "user", "content": question},
                {"role": "assistant", "content": answer}
            ])
            self.history = self.history[-(MAX_HISTORY_TURNS * 2):]
            return {
                "answer": answer, "original_answer": "",
                "knowledge": [], "rag_enabled": self.rag_enabled,
                "validation_enabled": self.validation_enabled,
                "validation_passed": None, "fallback_used": False,
                "validation_issues": [], "input_tokens": 0,
                "generated_tokens": 0, "retrieval_time": 0.0,
                "generation_time": 0.0, "validation_time": 0.0,
                "total_time": round(time.perf_counter()-start_time,4),
                "reached_token_limit": False,
                "answer_source": "network_tool", "tool_name": name
            }

        # Retrieve knowledge

        results = self.retrieve_knowledge(
            question
        )

        retrieval_time = (

            time.perf_counter()

            - start_time
        )

        # Prepare model input

        inputs, used_results = (
            self.prepare_input(

                question,

                results
            )
        )

        input_length = (
            inputs["input_ids"].shape[1]
        )

        if DEVICE == "cuda":

            torch.cuda.synchronize()

        generation_start = (
            time.perf_counter()
        )

        # Generate response

        outputs = self.model.generate(

            **inputs,

            max_new_tokens=MAX_NEW_TOKENS,

            do_sample=False,

            temperature=None,

            top_p=None,

            top_k=None,

            repetition_penalty=1.1,

            pad_token_id=(
                self.tokenizer.pad_token_id
            )
        )

        if DEVICE == "cuda":

            torch.cuda.synchronize()

        generation_time = (

            time.perf_counter()

            - generation_start
        )

        # Extract generated tokens

        generated_tokens = (
            outputs[0][input_length:]
        )

        original_answer = self.tokenizer.decode(

            generated_tokens,

            skip_special_tokens=True
        ).strip()

        # =================================
        # ANSWER VALIDATION
        # =================================

        validation_start = (
            time.perf_counter()
        )

        if self.validation_enabled:

            validation_result = (
                self.validator.validate(

                    question=question,

                    answer=original_answer,

                    results=used_results
                )
            )

        else:

            validation_result = {

                "answer": (
                    original_answer
                    or "Tôi chưa tạo được câu trả lời."
                ),

                "original_answer": original_answer,

                "validation_passed": None,

                "fallback_used": False,

                "issues": []
            }

        final_answer = (
            validation_result["answer"]
        )

        validation_time = (

            time.perf_counter()

            - validation_start
        )

        # Save final answer to history

        self.history.append({

            "role": "user",

            "content": question
        })

        self.history.append({

            "role": "assistant",

            "content": final_answer
        })

        self.history = self.history[

            -(MAX_HISTORY_TURNS * 2):

        ]

        total_time = (

            time.perf_counter()

            - start_time
        )

        return {

            "answer_source": "validator" if validation_result["fallback_used"] else "llm",
            "tool_name": None,
            "answer": final_answer,

            "original_answer": original_answer,

            "knowledge": used_results,

            "rag_enabled": self.rag_enabled,

            "validation_enabled":
                self.validation_enabled,

            "validation_passed":
                validation_result[
                    "validation_passed"
                ],

            "fallback_used":
                validation_result[
                    "fallback_used"
                ],

            "validation_issues":
                validation_result["issues"],

            "input_tokens": input_length,

            "generated_tokens": int(
                generated_tokens.shape[0]
            ),

            "retrieval_time": round(
                retrieval_time, 4
            ),

            "generation_time": round(
                generation_time, 4
            ),

            "validation_time": round(
                validation_time, 4
            ),

            "total_time": round(
                total_time, 4
            ),

            "reached_token_limit": (

                generated_tokens.shape[0]

                >= MAX_NEW_TOKENS
            )
        }


    # =================================
    # 9. CLEAR HISTORY
    # =================================

    def clear_history(self):

        self.history.clear()


# =====================================
# 10. INTERACTIVE CHAT
# =====================================

if __name__ == "__main__":

    chatbot = NetAIRAGChat()

    print("\nCommands:")

    print("exit           : Thoat")

    print("clear          : Xoa lich su")

    print("rag on         : Bat RAG")

    print("rag off        : Tat RAG")

    print("validation on  : Bat Validator")

    print("validation off : Tat Validator")

    print("status         : Xem trang thai")

    while True:

        question = input(
            "\nSinh vien: "
        ).strip()

        command = question.lower()

        if command == "exit":

            print("\nProgram finished.")

            break

        if command == "clear":

            chatbot.clear_history()

            print("Da xoa lich su hoi thoai.")

            continue

        if command == "rag on":

            chatbot.rag_enabled = True

            chatbot.clear_history()

            print("RAG enabled.")

            continue

        if command == "rag off":

            chatbot.rag_enabled = False

            chatbot.clear_history()

            print("RAG disabled.")

            continue

        if command == "validation on":

            chatbot.validation_enabled = True

            chatbot.clear_history()

            print("Answer Validation enabled.")

            continue

        if command == "validation off":

            chatbot.validation_enabled = False

            chatbot.clear_history()

            print("Answer Validation disabled.")

            continue

        if command == "status":

            print(
                "RAG:",
                chatbot.rag_enabled
            )

            print(
                "Validation:",
                chatbot.validation_enabled
            )

            print(
                "History turns:",
                len(chatbot.history) // 2
            )

            continue

        if not question:

            continue

        try:

            result = chatbot.answer(question)

            print("\n" + "=" * 60)

            print("RETRIEVED KNOWLEDGE")

            print("-" * 60)

            if result["knowledge"]:

                for item in result["knowledge"]:

                    print(

                        item["id"],

                        "|",

                        item["title"],

                        "| Score:",

                        item["score"]
                    )

            else:

                print("No retrieved knowledge.")

            # Original model output

            print("\n" + "-" * 60)

            print("Answer source:", result.get("answer_source"), result.get("tool_name"))
            print("ORIGINAL MODEL ANSWER")

            print(result["original_answer"])

            # Validation results

            print("\n" + "-" * 60)

            print("ANSWER VALIDATION")

            print(

                "Enabled:",

                result["validation_enabled"]
            )

            print(

                "Passed:",

                result["validation_passed"]
            )

            print(

                "Fallback used:",

                result["fallback_used"]
            )

            if result["validation_issues"]:

                print("Detected issues:")

                for issue in (
                    result["validation_issues"]
                ):

                    print("-", issue)

            else:

                print("Issues: None detected")

            # Final answer

            print("\n" + "-" * 60)

            print("NetAI - FINAL ANSWER:")

            print(result["answer"])

            # Performance metrics

            print("\n" + "-" * 60)

            print("PERFORMANCE")

            print(

                "RAG enabled:",

                result["rag_enabled"]
            )

            print(

                "Input tokens:",

                result["input_tokens"]
            )

            print(

                "Generated tokens:",

                result["generated_tokens"]
            )

            print(

                "Retrieval time:",

                result["retrieval_time"],

                "seconds"
            )

            print(

                "Generation time:",

                result["generation_time"],

                "seconds"
            )

            print(

                "Validation time:",

                result["validation_time"],

                "seconds"
            )

            print(

                "Total time:",

                result["total_time"],

                "seconds"
            )

            if result["reached_token_limit"]:

                print(

                    "WARNING: Reached "

                    "maximum generation length."
                )

            print("=" * 60)

        except Exception as error:

            print("\nERROR:", error)
