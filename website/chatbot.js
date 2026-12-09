
document.addEventListener("DOMContentLoaded", function () {

    const messageInput = document.getElementById("messageInput");
    const sendButton = document.getElementById("sendButton");
    const chatBox = document.getElementById("chatBox");

    if (!messageInput || !sendButton || !chatBox) {
        console.error("NetAI: Không tìm thấy thành phần giao diện chat.");
        return;
    }

    // =====================================
    // 1. CONFIGURATION
    // =====================================

    const conversationHistory = [];
    // New page = new conversation; no cross-tab evidence sharing.
    const conversationId = Array.from(crypto.getRandomValues(new Uint8Array(16)),
        b => b.toString(16).padStart(2, "0")).join("");
    const MAX_HISTORY_MESSAGES = 6;
    const REQUEST_TIMEOUT = 135000;

    let diagnosisActive = false;


    // =====================================
    // 2. ESCAPE HTML
    // =====================================

    function escapeHtml(text) {

        const div = document.createElement("div");

        div.textContent = String(text ?? "");

        return div.innerHTML;
    }


    // =====================================
    // 3. FORMAT INLINE MARKDOWN
    // =====================================

    function formatInline(text) {

        let safe = escapeHtml(text);

        safe = safe.replace(
            /`([^`\n]+)`/g,
            "<code>$1</code>"
        );

        safe = safe.replace(
            /\*\*(.*?)\*\*/g,
            "<strong>$1</strong>"
        );

        safe = safe.replace(
            /\*([^*\n]+)\*/g,
            "<em>$1</em>"
        );

        return safe;
    }


    // =====================================
    // 4. FORMAT AI RESPONSE
    // =====================================

    function formatAIResponse(message) {

        let text = String(message ?? "");

        text = text.replace(/\r\n?/g, "\n");

        const codeBlocks = [];

        text = text.replace(
            /```([a-zA-Z0-9_-]*)[ \t]*\n([\s\S]*?)```/g,

            function (match, language, code) {

                const index = codeBlocks.length;

                codeBlocks.push({
                    language: language,
                    code: code
                });

                return `NETAI_CODE_BLOCK_${index}_END`;
            }
        );

        const lines = text.split("\n");

        const result = [];

        for (let line of lines) {

            line = line.trim();

            // Empty line

            if (line === "") {

                result.push(
                    '<div class="ai-spacer"></div>'
                );

                continue;
            }

            // Markdown heading

            const heading = line.match(
                /^#{1,6}\s+(.+)$/
            );

            if (heading) {

                result.push(
                    '<div class="ai-heading"><strong>' +
                    formatInline(heading[1]) +
                    "</strong></div>"
                );

                continue;
            }

            // Horizontal line

            if (/^[-*_]{3,}$/.test(line)) {

                result.push("<hr>");

                continue;
            }

            // Numbered list

            const numbered = line.match(
                /^(?:\*\*)?(\d+)\.(?:\*\*)?\s+(.*)$/
            );

            if (numbered) {

                result.push(
                    '<div class="ai-list-item">' +
                    "<strong>" +
                    numbered[1] +
                    ".</strong> " +
                    formatInline(numbered[2]) +
                    "</div>"
                );

                continue;
            }

            // Bullet list

            const bullet = line.match(
                /^[-*]\s+(.*)$/
            );

            if (bullet) {

                result.push(
                    '<div class="ai-list-item">• ' +
                    formatInline(bullet[1]) +
                    "</div>"
                );

                continue;
            }

            // Normal text

            result.push(
                "<div>" +
                formatInline(line) +
                "</div>"
            );
        }

        let html = result.join("");

        // Restore code blocks

        html = html.replace(
            /NETAI_CODE_BLOCK_(\d+)_END/g,

            function (match, index) {

                const block = codeBlocks[Number(index)];

                if (!block) {
                    return "";
                }

                return (
                    '<pre class="ai-code"><code>' +
                    escapeHtml(block.code) +
                    "</code></pre>"
                );
            }
        );

        return html;
    }


    // =====================================
    // 5. DISPLAY USER MESSAGE
    // =====================================

    function addUserMessage(message) {

        const messageDiv = document.createElement("div");

        messageDiv.className = "message user-message";

        messageDiv.innerHTML = `
            <div class="message-content">
                <div class="message-name">Bạn</div>
                <div class="message-text">
                    ${escapeHtml(message)}
                </div>
            </div>
        `;

        chatBox.appendChild(messageDiv);

        chatBox.scrollTop = chatBox.scrollHeight;
    }


    // =====================================
    // 6. DISPLAY AI MESSAGE
    // =====================================

    function addAIMessage(message) {

        const messageDiv = document.createElement("div");

        messageDiv.className = "message ai-message";

        messageDiv.innerHTML = `
            <div class="avatar">AI</div>
            <div class="message-content">
                <div class="message-name">NetAI</div>
                <div class="message-text">
                    ${formatAIResponse(message)}
                </div>
            </div>
        `;

        chatBox.appendChild(messageDiv);

        chatBox.scrollTop = chatBox.scrollHeight;
    }


    // =====================================
    // 7. LOADING MESSAGE
    // =====================================

    function addLoadingMessage() {

        const messageDiv = document.createElement("div");

        messageDiv.className = "message ai-message";

        messageDiv.id = "loadingMessage";

        messageDiv.innerHTML = `
            <div class="avatar">AI</div>
            <div class="message-content">
                <div class="message-name">NetAI</div>
                <div class="message-text">
                    Đang phân tích sự cố...
                </div>
            </div>
        `;

        chatBox.appendChild(messageDiv);

        chatBox.scrollTop = chatBox.scrollHeight;
    }


    function removeLoadingMessage() {

        const loadingMessage =
            document.getElementById("loadingMessage");

        if (loadingMessage) {

            loadingMessage.remove();
        }
    }


    // =====================================
    // 8. SAVE CONVERSATION HISTORY
    // =====================================

    function updateConversationHistory(
        message,
        answer
    ) {

        conversationHistory.push({

            role: "user",

            content: message
        });

        conversationHistory.push({

            role: "assistant",

            content: answer
        });

        // Keep last 3 user-assistant pairs

        while (
            conversationHistory.length >
            MAX_HISTORY_MESSAGES
        ) {

            conversationHistory.shift();
        }
    }


    // =====================================
    // 9. SAVE CHAT TO DATABASE
    // =====================================

    async function saveChat(message, answer, requestId) {

        try {

            const response = await fetch(
                "save_chat.php",
                {
                    method: "POST",

                    credentials: "same-origin",

                    headers: {
                        "Content-Type":
                            "application/x-www-form-urlencoded"
                    },

                    body:
                        "user_message=" +
                        encodeURIComponent(message) +

                        "&ai_response=" +
                        encodeURIComponent(answer) + "&request_id=" + encodeURIComponent(requestId)
                }
            );

            const result = await response.json();

            if (!response.ok || !result.success) {

                console.error(
                    "Không lưu được lịch sử chat:",
                    result.message || response.status
                );

                return;
            }

            console.log(
                "Đã lưu lịch sử chat."
            );

        } catch (error) {

            console.error(
                "Lỗi save_chat.php:",
                error
            );
        }
    }


    // =====================================
    // 10. NORMALIZE DIAGNOSIS TEXT
    // =====================================

    function normalizeDiagnosis(text) {

        return String(text ?? "")

            .toLowerCase()

            .normalize("NFD")

            .replace(/[\u0300-\u036f]/g, "")

            .replace(/đ/g, "d")

            .replace(/[*`#]/g, "")

            .replace(/\s+/g, " ")

            .trim();
    }


    // =====================================
    // 11. CLASSIFY DIAGNOSIS MESSAGE
    // =====================================

    function isDiagnosisMessage(message, answer) {
        const q = normalizeDiagnosis(message);
        const a = normalizeDiagnosis(answer);
        // Raw diagnostic output is evidence, even when all tests succeed.
        const raw = /\bwindows ip configuration\b/.test(q) && /\badapter\b/.test(q)
            || /\bpinging\s+.+?\s+with\s+\d+\s+bytes\s+of\s+data\s*:/.test(q)
            || /\bserver\s*:\s*.+?\baddress\s*:/.test(q) && /\b(?:name\s*:|(?:dns request timed out|non-existent domain|nxdomain|server failed|query refused|servfail)\b)/.test(q);
        if (raw) return true;
        // Pure commands do not constitute diagnostic evidence.
        if (/^(?:[a-z]:\\[^>]*>\s*)?(?:ipconfig(?:\s+\/all)?|(?:ping|nslookup)(?:\s+[\w.:%/-]+)+)$/i.test(message.trim())) return false;
        const knowledge = /\b(la gi|co tac dung gi|dung de lam gi|co y nghia gi|khac nhau nhu the nao|phan biet|dinh nghia|giai thich khai niem|nguyen ly hoat dong)\b/;
        if (knowledge.test(q)) return false;
        const resolved = /\b(da khac phuc duoc loi|da sua duoc loi|da het loi|website (?:da )?truy cap binh thuong|da vao mang duoc|internet da hoat dong binh thuong)\b/;
        if (resolved.test(q) && !/\b(chua|neu|gia su|van loi|van khong)\b/.test(q) && !message.includes('?')) {
            diagnosisActive = false;
            return true;
        }
        if (/\b(tong hop|ket luan chan doan)\b/.test(q) && /\btong hop chan doan tu ket qua ban cung cap\b/.test(a)) return true;
        const problem = /\b(khong truy cap|khong ket noi|khong mo duoc|khong vao duoc|khong co internet|mat mang|mat internet|loi mang|loi dns|loi dhcp|loi wifi|loi wi-fi|loi gateway|xung dot ip|dns request timed out|destination host unreachable|request timed out|media disconnected|mang cham|wifi cham|wi-fi cham|mat goi tin)\b/;
        if (problem.test(q)) {
            diagnosisActive = true;
            return true;
        }
        return diagnosisActive && /\b(toi da chay|toi da kiem tra|toi da thu|toi ping|toi chay nslookup|toi chay ipconfig|ket qua ping|ket qua nslookup|dia chi ip la|gateway la|van bi loi|van khong|da thuc hien)\b/.test(q);
    }


    // =====================================
    // 12. SPLIT DIAGNOSIS AND SOLUTION
    // =====================================

    function splitDiagnosisAnswer(answer) {

        const diagnosis = [];

        const solution = [];

        let inCode = false;

        const lines = String(answer ?? "")
            .replace(/\r\n?/g, "\n")
            .split("\n");

        for (let line of lines) {

            line = line.trim();

            if (!line) {

                continue;
            }

            // Preserve commands inside code blocks

            if (line.startsWith("```")) {

                inCode = !inCode;

                continue;
            }

            if (inCode) {

                solution.push(line);

                continue;
            }

            // Remove list markers

            line = line.replace(
                /^(?:\*\*)?\d+[.)](?:\*\*)?\s+/,
                ""
            );

            line = line.replace(
                /^[-*•]\s+/,
                ""
            );

            // Split sentences without splitting IPs

            const sentences = line.split(
                /(?<=[.!?])\s+(?=\p{Lu})/u
            );

            for (const sentence of sentences) {

                const part = sentence.trim();

                if (!part) {

                    continue;
                }

                const q = normalizeDiagnosis(part);

                // Detect instructions

                const instruction =
                    /^(ban hay|hay|can|nen|thu|kiem tra|chay|mo|nhap|gui|tiep theo|buoc tiep theo|thuc hien|su dung|chua can|khong can|vui long)\b/
                    .test(q);

                // Detect network commands

                const command =
                    !/^(?:ping|nslookup)\b.*:/.test(q) &&
                    /^(ipconfig|ping|nslookup|tracert|pathping|netstat|netsh|arp|route|test-netconnection|get-netipconfiguration|get-netadapter|exit)\b/i
                    .test(part.replace(/^`/, ""))

                    &&

                    !/^(ipconfig|ping|nslookup)\s+(la|co|cho|nghia)\b/
                    .test(q);

                // Detect conditional instructions

                const conditional =
                    /^neu\b/.test(q)

                    &&

                    /\b(kiem tra|hay|thu|tap trung|cung cap|khong can|thay doi)\b/
                    .test(q);

                if (
                    instruction ||
                    command ||
                    conditional
                ) {

                    solution.push(part);

                } else {

                    diagnosis.push(part);
                }
            }
        }

        return {

            diagnosis:
                diagnosis.join("\n\n") ||
                "Chưa có kết luận chẩn đoán cụ thể.",

            solution:
                solution.join("\n\n") ||
                "Chưa có hướng dẫn khắc phục cụ thể."
        };
    }


    // =====================================
    // 13. SAVE DIAGNOSIS TO DATABASE
    // =====================================

    async function saveDiagnosis(problem, answer, requestId) {

        // Do not save general knowledge questions

        if (!isDiagnosisMessage(problem, answer)) {

            console.log(
                "NetAI: Không lưu vào lịch sử chẩn đoán."
            );

            return;
        }

        const separated =
            splitDiagnosisAnswer(answer);

        const characters = Array.from(problem);

        // Maximum 255 characters

        const shortProblem =
            characters.length > 255

                ? characters.slice(0, 252).join("") + "..."

                : problem;

        try {

            const payload = new URLSearchParams({

                request_id: requestId,

                problem: shortProblem,

                diagnosis: separated.diagnosis,

                solution: separated.solution
            });

            const response = await fetch(
                "save_diagnosis.php",
                {
                    method: "POST",

                    credentials: "same-origin",

                    headers: {

                        "Content-Type":
                            "application/x-www-form-urlencoded; charset=UTF-8"
                    },

                    body: payload.toString()
                }
            );

            const result = await response.json();

            if (!response.ok || !result.success) {

                console.error(

                    "Không lưu được lịch sử chẩn đoán:",

                    result.message || response.status
                );

                return;
            }

            console.log(
                "Đã lưu lịch sử chẩn đoán."
            );

        } catch (error) {

            console.error(

                "Lỗi lưu chẩn đoán:",

                error
            );
        }
    }


    // =====================================
    // 14. SEND MESSAGE TO LOCAL AI
    // =====================================

    async function sendMessage() {

        const message = messageInput.value.trim();

        if (
            message === "" ||
            sendButton.disabled
        ) {

            return;
        }

        if (message.length > 4000) {

            addAIMessage(
                "Câu hỏi quá dài. Vui lòng rút gọn."
            );

            return;
        }

        addUserMessage(message);

        messageInput.value = "";

        sendButton.disabled = true;

        messageInput.disabled = true;

        addLoadingMessage();

        const controller = new AbortController();

        const timeoutId = setTimeout(

            function () {

                controller.abort();
            },

            REQUEST_TIMEOUT
        );

        try {

            // Send JSON to PHP backend

            const payload = {

                message: message,

                conversation_id: conversationId,
                history: conversationHistory
            };

            const response = await fetch(
                "chat.php",
                {
                    method: "POST",

                    credentials: "same-origin",

                    headers: {

                        "Content-Type":
                            "application/json; charset=utf-8",

                        "Accept":
                            "application/json"
                    },

                    body: JSON.stringify(payload),

                    signal: controller.signal
                }
            );

            // Read raw response

            const rawResponse = await response.text();

            let data;

            try {

                data = JSON.parse(
                    rawResponse.replace(/^\uFEFF/, "")
                );

            } catch (parseError) {

                console.error(

                    "PHP trả về dữ liệu không phải JSON:",

                    rawResponse
                );

                throw new Error(
                    "Phản hồi từ chat.php không hợp lệ."
                );
            }

            removeLoadingMessage();

            // Handle API errors

            if (!response.ok || !data.success) {

                console.error(

                    "NetAI API error:",

                    response.status,

                    data
                );

                const errorMessage =

                    data.response ||

                    data.message ||

                    data.detail ||

                    "Máy chủ chưa xử lý được yêu cầu.";

                addAIMessage(

                    typeof errorMessage === "string"

                        ? errorMessage

                        : "Dữ liệu yêu cầu không hợp lệ."
                );

                return;
            }

            // Validate final response

            if (
                typeof data.response !== "string" ||
                data.response.trim() === ""
            ) {

                throw new Error(
                    "NetAI trả về câu trả lời rỗng."
                );
            }

            // Display answer

            addAIMessage(data.response);

            // Update conversation context

            updateConversationHistory(

                message,

                data.response
            );

            // Local AI information

            console.log(

                "NetAI Model:",

                data.model || "NetAI-LoRA-v2"
            );

            console.log(

                "RAG Sources:",

                data.sources || []
            );

            console.log(

                "AI Performance:",

                data.performance || {}
            );

            console.log(

                "Fallback used:",

                data.fallback_used
            );

            const requestId = Array.from(crypto.getRandomValues(new Uint8Array(16)), b => b.toString(16).padStart(2, "0")).join("");

            // Save chat history

            await saveChat(

                message,

                data.response, requestId
            );

            // Save diagnostic history if relevant

            await saveDiagnosis(

                message,

                data.response, requestId
            );

        } catch (error) {

            removeLoadingMessage();

            console.error(

                "Lỗi gửi câu hỏi:",

                error
            );

            if (error.name === "AbortError") {

                addAIMessage(

                    "Máy chủ AI phản hồi quá thời gian " +

                    "cho phép. Vui lòng thử lại."
                );

            } else {

                addAIMessage(

                    "Không thể xử lý yêu cầu NetAI.\n\n" +

                    "Chi tiết: " +

                    error.message +

                    "\n\nVui lòng kiểm tra kết nối máy chủ."
                );
            }

        } finally {

            clearTimeout(timeoutId);

            removeLoadingMessage();

            sendButton.disabled = false;

            messageInput.disabled = false;

            messageInput.focus();
        }
    }


    // =====================================
    // 15. EVENT LISTENERS
    // =====================================

    sendButton.addEventListener(

        "click",

        sendMessage
    );

    messageInput.addEventListener(

        "keydown",

        function (event) {

            if (
                event.key === "Enter" &&
                !event.shiftKey
            ) {

                event.preventDefault();

                sendMessage();
            }
        }
    );

    console.log(
        "NetAI Local AI Chatbot initialized."
    );

});
