
import time
import torch

from pathlib import Path

from transformers import (
    AutoTokenizer,
    AutoModelForCausalLM
)

from peft import PeftModel

from retriever import KnowledgeRetriever


# =====================================
# 1. CONFIGURATION
# =====================================

BASE_DIR = Path(__file__).resolve().parent.parent

BASE_MODEL_PATH = (
    BASE_DIR
    / "model"
    / "Qwen2.5-0.5B-Instruct"
)

LORA_MODEL_PATH = (
    BASE_DIR
    / "model"
    / "NetAI-LoRA-v2"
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

1. Trả lời bằng tiếng Việt.
2. Ưu tiên kiến thức tham chiếu được cung cấp.
3. Trình bày rõ ràng, ngắn gọn và chính xác.
4. Phân biệt nguyên nhân có thể xảy ra
   với nguyên nhân đã được xác nhận.
5. Không tự bịa câu lệnh hoặc kết quả kiểm tra.
6. Không giả định người dùng đã thực hiện
   thao tác nếu chưa có xác nhận.
7. Không lặp lại bước kiểm tra đã hoàn thành.
8. Ưu tiên các thao tác kiểm tra an toàn.
9. Không yêu cầu tắt toàn bộ tường lửa
   hoặc phần mềm bảo vệ máy tính.
10. Nếu chưa đủ thông tin, hãy hỏi thêm
    hoặc hướng dẫn bước kiểm tra tiếp theo.
11. Các địa chỉ IP trong kiến thức tham chiếu
    chỉ là ví dụ nếu không được xác nhận.
12. Không khẳng định đã trực tiếp kiểm tra
    hoặc sửa lỗi trên máy người dùng.

Chỉ sử dụng kiến thức tham chiếu phù hợp
với câu hỏi hiện tại.
""".strip()


# =====================================
# 3. NETAI RAG CHAT CLASS
# =====================================

class NetAIRAGChat:

    def __init__(self):

        print("=" * 60)
        print("NETAI - LORA + RAG")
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

        # Select data type

        dtype = (
            torch.float16
            if DEVICE == "cuda"
            else torch.float32
        )

        # Load base model

        print("\nLoading base model...")

        base_model = (
            AutoModelForCausalLM.from_pretrained(

                str(BASE_MODEL_PATH),

                torch_dtype=dtype,

                local_files_only=True
            )
        )

        base_model = base_model.to(
            DEVICE
        )

        # Load LoRA adapter

        print("\nLoading NetAI-LoRA-v2...")

        self.model = PeftModel.from_pretrained(

            base_model,

            str(LORA_MODEL_PATH),

            is_trainable=False,

            local_files_only=True
        )

        self.model = self.model.to(
            DEVICE
        )

        self.model.eval()

        # Conversation history

        self.history = []

        self.rag_enabled = True

        print("\nModel loaded successfully.")

        print(
            "RAG:",
            "Enabled"
        )

        print("=" * 60)


    # =================================
    # 4. RETRIEVE KNOWLEDGE
    # =================================

    def retrieve_knowledge(
        self,
        question
    ):

        if not self.rag_enabled:

            return []

        search_question = question

        # Add previous user question
        # for short follow-up messages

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

        if self.history:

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

        results = self.retriever.search(

            search_question,

            top_k=TOP_K,

            min_score=MIN_SCORE
        )

        return results


    # =================================
    # 5. BUILD KNOWLEDGE CONTEXT
    # =================================

    def build_context(
        self,
        results
    ):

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

            contexts.append(
                context
            )

        return "\n\n".join(
            contexts
        )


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

        messages.extend(
            history
        )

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

        selected_results = list(
            results
        )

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
    # 8. GENERATE ANSWER
    # =================================

    @torch.inference_mode()
    def answer(
        self,
        question
    ):

        question = question.strip()

        if not question:

            raise ValueError(
                "Câu hỏi không được để trống."
            )

        start_time = time.perf_counter()

        # Retrieve knowledge

        results = self.retrieve_knowledge(
            question
        )

        retrieval_time = (

            time.perf_counter()

            - start_time
        )

        # Build model input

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

        # Extract only generated tokens

        generated_tokens = (

            outputs[0][input_length:]
        )

        response = self.tokenizer.decode(

            generated_tokens,

            skip_special_tokens=True
        ).strip()

        if not response:

            response = (

                "Tôi chưa tạo được câu trả lời. "

                "Bạn vui lòng mô tả lại sự cố."
            )

        # Save conversation history

        self.history.append({

            "role": "user",

            "content": question
        })

        self.history.append({

            "role": "assistant",

            "content": response
        })

        self.history = self.history[

            -(MAX_HISTORY_TURNS * 2):

        ]

        total_time = (

            time.perf_counter()

            - start_time
        )

        return {

            "answer": response,

            "knowledge": used_results,

            "rag_enabled": self.rag_enabled,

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

    print("exit    : Thoat chuong trinh")

    print("clear   : Xoa lich su hoi thoai")

    print("rag on  : Bat RAG")

    print("rag off : Tat RAG")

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

        if not question:

            continue

        try:

            result = chatbot.answer(
                question
            )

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

            print("\n" + "-" * 60)

            print("NetAI:")

            print(result["answer"])

            print("\n" + "-" * 60)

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
