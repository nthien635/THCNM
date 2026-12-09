
import time

from rag_chat import NetAIRAGChat as BaseRAGChat

from conversation_manager import ConversationManager
import network_diagnosis_engine as diagnosis


class NetAIRAGChat(BaseRAGChat):

    def __init__(self):

        super().__init__()

        self.conversation_manager = (
            ConversationManager()
        )

        print("Network Diagnosis Engine:", diagnosis.VERSION)

        print(
            "Conversation Manager:",
            self.conversation_manager.VERSION
        )


    # =================================
    # 1. RETRIEVE RELEVANT KNOWLEDGE
    # =================================

    def retrieve_knowledge(self, question):

        results = super().retrieve_knowledge(
            question
        )

        state = (
            self.conversation_manager.build_state(
                self.history,
                question
            )
        )

        return (
            self.conversation_manager.filter_knowledge(
                results,
                state
            )
        )


    # =================================
    # 2. ADD STRUCTURED CONTEXT
    # =================================

    def build_messages(
        self,
        question,
        results,
        history
    ):

        messages = super().build_messages(
            question,
            results,
            history
        )

        state = (
            self.conversation_manager.build_state(
                history,
                question
            )
        )

        context = (
            self.conversation_manager.build_context(
                state
            )
        )

        if context:

            messages[0]["content"] += (
                "\n\n" + context
            )

        return messages


    # =================================
    # 3. GENERATE CONTEXT-AWARE ANSWER
    # =================================

    def answer(self, question):

        start = time.perf_counter()

        # Scope history to the latest standalone incident.
        self.history = diagnosis.scope_history(
            self.history, question, self.conversation_manager.is_resolved
        )
        # API supplies a separate, longer user-evidence history.
        diagnostic_history = getattr(self, "diagnostic_history", None)
        evidence = diagnosis.collect(
            self.history if diagnostic_history is None else diagnostic_history,
            question, self.conversation_manager.is_resolved
        )

        # Build state before base answer()
        # appends the current question to history.

        state = (
            self.conversation_manager.build_state(
                self.history,
                question
            )
        )

        # Preserve the original AI pipeline.

        result = super().answer(question)

        if result.get("answer_source") == "network_tool":
            result.update(context_override=False, context_reason=None,
                          conversation_state=state, diagnosis_state=evidence,
                          context_processing_time=0.0,
                          total_time=round(time.perf_counter()-start,4))
            return result

        context_start = time.perf_counter()

        context_override = False

        context_reason = None

        # Apply additional rules only when
        # answer validation is enabled.

        if self.validation_enabled:

            guided = (
                self.conversation_manager.guided_answer(
                    question,
                    state
                )
            )

            # Add deterministic handling for new incidents and summaries.
            engine_answer = diagnosis.guided(question, evidence)
            if engine_answer is not None:
                guided = engine_answer

            if guided is not None:

                context_reason, corrected_answer = guided

                result["answer"] = corrected_answer

                context_override = True

            else:

                relevance_issue = (
                    self.conversation_manager.check_relevance(
                        result["answer"],
                        state
                    )
                )

                if relevance_issue:

                    context_reason = relevance_issue

                    result["answer"] = (
                        "Để khoanh vùng sự cố mạng, "
                        "bạn hãy cung cấp thêm thông tin "
                        "về kết nối hiện tại và "
                        "thông báo lỗi cụ thể.\n\n"

                        "Tôi sẽ dựa trên các thông tin "
                        "đó để đề xuất bước kiểm tra "
                        "phù hợp."
                    )

                    context_override = True

            if context_override:

                # Recheck the replacement for known
                # invalid or unsafe commands.

                corrected = result["answer"]

                issues = (
                    self.validator.detect_invalid_commands(
                        corrected
                    )
                    +
                    self.validator.detect_unsafe_commands(
                        corrected
                    )
                    +
                    self.validator.detect_capability_claims(
                        corrected
                    )
                )

                if issues:

                    result["answer"] = (
                        "Tôi chưa có đủ thông tin "
                        "để đề xuất bước tiếp theo "
                        "phù hợp. Bạn hãy cung cấp "
                        "kết quả kiểm tra thực tế."
                    )

                    result["validation_issues"].extend(
                        issues
                    )

                result["fallback_used"] = True

                result["validation_issues"].append(
                    f"Context override: {context_reason}"
                )

                # None means a rule replaced the output.
                # It is not a factual accuracy score.

                if result["validation_passed"] is not False:

                    result["validation_passed"] = None

                # Replace the saved assistant message
                # with the actual final response.

                if (
                    self.history
                    and self.history[-1]["role"]
                    == "assistant"
                ):

                    self.history[-1]["content"] = (
                        result["answer"]
                    )

        if context_override:
            result["answer_source"] = "diagnosis_rule"
        result["context_override"] = context_override

        result["context_reason"] = context_reason

        result["conversation_state"] = state
        result["diagnosis_state"] = evidence

        result["context_processing_time"] = round(
            time.perf_counter() - context_start,
            4
        )

        result["total_time"] = round(
            time.perf_counter() - start,
            4
        )

        return result


# =====================================
# 4. INTERACTIVE TEST
# =====================================

if __name__ == "__main__":

    chatbot = NetAIRAGChat()

    print("\nNETAI - CONTEXT CHAT V2 (Diagnosis Engine V1)")

    print("Commands: exit | clear")

    while True:

        question = input(
            "\nSinh vien: "
        ).strip()

        if question.lower() == "exit":
            break

        if question.lower() == "clear":

            chatbot.clear_history()

            print("Da xoa lich su.")

            continue

        if not question:
            continue

        try:

            result = chatbot.answer(question)

            print("\n" + "=" * 60)

            print("CONVERSATION STATE")

            for key, value in (
                result["conversation_state"].items()
            ):

                print(f"{key}: {value}")

            print("\nRETRIEVED KNOWLEDGE")

            for item in result["knowledge"]:

                print(
                    item["id"],
                    "|",
                    item["title"],
                    "|",
                    item["score"]
                )

            print("\nORIGINAL MODEL ANSWER")

            print(result["original_answer"])

            print("\nCONTEXT OVERRIDE")

            print(
                "Used:",
                result["context_override"]
            )

            print(
                "Reason:",
                result["context_reason"]
            )

            print("\nNETAI - FINAL ANSWER")

            print(result["answer"])

            print(
                "\nTotal time:",
                result["total_time"],
                "seconds"
            )

            print("=" * 60)

        except Exception as error:

            print("ERROR:", error)
