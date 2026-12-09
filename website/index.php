
<?php

session_start();

if (!isset($_SESSION["user_id"])) {
    header("Location: login.php");
    exit;
}

$fullName = htmlspecialchars(
    $_SESSION["full_name"] ?? "Người dùng",
    ENT_QUOTES,
    "UTF-8"
);

?>

<!DOCTYPE html>
<html lang="vi">

<head>

    <meta charset="UTF-8">

    <meta name="viewport"
          content="width=device-width, initial-scale=1.0">

    <title>NetAI - Trợ lý chẩn đoán mạng</title>

    <link rel="stylesheet" href="chatbot.css?v=4">

</head>

<body>

<div class="app-layout">

    <!-- SIDEBAR -->

    <aside class="sidebar" id="sidebar">

        <div class="brand">

            <div class="brand-icon">

                <svg width="25" height="25"
                     viewBox="0 0 24 24"
                     fill="none"
                     stroke="currentColor"
                     stroke-width="1.8">

                    <circle cx="12" cy="5" r="3"/>
                    <circle cx="5" cy="19" r="3"/>
                    <circle cx="19" cy="19" r="3"/>

                    <path d="M10.5 8L6.5 16"/>
                    <path d="M13.5 8L17.5 16"/>
                    <path d="M8 19H16"/>

                </svg>

            </div>

            <div class="brand-text">

                <h1>NetAI</h1>

                <span>Network Assistant</span>

            </div>

        </div>


        <!-- NEW CHAT -->

        <button class="new-chat-button"
                id="newChatButton">

            <span class="plus-icon">+</span>

            Cuộc trò chuyện mới

        </button>


        <!-- MENU -->

        <div class="menu-label">
            KHÔNG GIAN LÀM VIỆC
        </div>

        <nav class="navigation">

            <a href="index.php"
               class="nav-item active">

                <svg viewBox="0 0 24 24">

                    <path d="M21 11.5a8.4 8.4 0 0 1-.9 3.8
                    8.5 8.5 0 0 1-7.6 4.7
                    8.4 8.4 0 0 1-3.8-.9
                    L3 21l1.9-5.7
                    a8.4 8.4 0 0 1-.9-3.8
                    8.5 8.5 0 0 1 4.7-7.6
                    8.4 8.4 0 0 1 3.8-.9h.5
                    a8.5 8.5 0 0 1 8 8z"/>

                </svg>

                Trò chuyện

            </a>

            <a href="history.php"
               class="nav-item">

                <svg viewBox="0 0 24 24">

                    <circle cx="12" cy="12" r="9"/>

                    <path d="M12 7v5l3 2"/>

                </svg>

                Lịch sử trò chuyện

            </a>

            <a href="diagnosis_history.php"
               class="nav-item">

                <svg viewBox="0 0 24 24">

                    <rect x="5" y="4"
                          width="14" height="17"
                          rx="2"/>

                    <path d="M9 4V2h6v2"/>
                    <path d="M8 10h8"/>
                    <path d="M8 14h8"/>
                    <path d="M8 18h5"/>

                </svg>

                Lịch sử chẩn đoán

            </a>

        </nav>


        <div class="menu-label">
            HỆ THỐNG
        </div>

        <div class="system-card">

            <div class="system-title">

                <span class="system-dot"></span>

                NetAI Local

            </div>

            <p>Mô hình AI cục bộ</p>

            <div class="technology-tags">

                <span>LLM</span>

                <span>LoRA</span>

                <span>RAG</span>

            </div>

        </div>


        <!-- SIDEBAR FOOTER -->

        <div class="sidebar-footer">

            <div class="user-profile">

                <div class="user-avatar">
                    U
                </div>

                <div class="user-info">

                    <strong><?= $fullName ?></strong>

                    <span>Tài khoản NetAI</span>

                </div>

            </div>

            <a href="logout.php"
               class="logout-button">

                <svg viewBox="0 0 24 24">

                    <path d="M10 17l5-5-5-5"/>
                    <path d="M15 12H3"/>

                    <path d="M14 3h5a2 2 0 0 1 2 2
                             v14a2 2 0 0 1-2 2h-5"/>

                </svg>

                Đăng xuất

            </a>

            <div class="sidebar-version">
                NetAI • Version 2.0
            </div>

        </div>

    </aside>


    <div class="sidebar-overlay"
         id="sidebarOverlay"></div>


    <!-- MAIN CONTENT -->

    <main class="main-panel">

        <header class="topbar">

            <div class="topbar-left">

                <button class="menu-toggle"
                        id="menuToggle"
                        aria-label="Mở menu"
                        aria-expanded="false">

                    ☰

                </button>

                <div>

                    <h2>Trợ lý chẩn đoán mạng</h2>

                    <p>
                        Hỗ trợ sinh viên học tập và xử lý sự cố
                    </p>

                </div>

            </div>


            <!-- AI STATUS -->

            <div class="model-indicator"
                 id="aiStatus"
                 data-status="unknown"
                 role="status"
                 aria-live="polite">

                <span class="indicator-dot"></span>

                <span id="aiStatusText">
                    Đang kiểm tra AI
                </span>

            </div>

        </header>


        <!-- CHAT CONTENT -->

        <div class="chat-box" id="chatBox">

            <section class="welcome-screen"
                     id="welcomeScreen">

                <div class="welcome-icon">

                    <svg width="42" height="42"
                         viewBox="0 0 24 24"
                         fill="none"
                         stroke="currentColor"
                         stroke-width="1.5">

                        <circle cx="12" cy="5" r="3"/>
                        <circle cx="5" cy="19" r="3"/>
                        <circle cx="19" cy="19" r="3"/>

                        <path d="M10.5 8L6.5 16"/>
                        <path d="M13.5 8L17.5 16"/>
                        <path d="M8 19H16"/>

                    </svg>

                </div>

                <div class="welcome-badge">
                    TRỢ LÝ AI MẠNG MÁY TÍNH
                </div>

                <h1>
                    Xin chào! Tôi là <span>NetAI</span>
                </h1>

                <p class="welcome-description">

                    Tôi có thể hỗ trợ bạn phân tích,
                    chẩn đoán và hướng dẫn khắc phục
                    các sự cố mạng máy tính.

                </p>

                <p class="suggestion-label">
                    Bạn đang gặp vấn đề gì?
                </p>


                <!-- SUGGESTION CARDS -->

                <div class="suggestion-grid">

                    <button class="suggestion-card"
                            data-prompt="Máy tính của tôi không truy cập được Internet.">

                        <span class="suggestion-icon">
                            🌐
                        </span>

                        <strong>Không có Internet</strong>

                        <small>
                            Kiểm tra kết nối và Gateway
                        </small>

                    </button>


                    <button class="suggestion-card"
                            data-prompt="Máy tính của tôi không kết nối được Wi-Fi.">

                        <span class="suggestion-icon">
                            📶
                        </span>

                        <strong>Lỗi kết nối Wi-Fi</strong>

                        <small>
                            Kiểm tra mạng không dây
                        </small>

                    </button>


                    <button class="suggestion-card"
                            data-prompt="Máy tính của tôi có thể ping địa chỉ IP nhưng không truy cập được tên miền.">

                        <span class="suggestion-icon">
                            🔍
                        </span>

                        <strong>Lỗi DNS</strong>

                        <small>
                            Kiểm tra phân giải tên miền
                        </small>

                    </button>


                    <button class="suggestion-card"
                            data-prompt="Kết nối mạng của tôi rất chậm. Hãy hướng dẫn kiểm tra.">

                        <span class="suggestion-icon">
                            ⚡
                        </span>

                        <strong>Mạng chậm</strong>

                        <small>
                            Kiểm tra độ trễ và mất gói tin
                        </small>

                    </button>

                </div>


                <div class="welcome-note">

                    Bạn có thể gửi trực tiếp kết quả

                    <code>ipconfig</code>,

                    <code>ping</code> hoặc

                    <code>nslookup</code>

                    để NetAI phân tích.

                </div>

            </section>

        </div>


        <!-- INPUT -->

        <div class="composer">

            <div class="input-area">

                <div class="input-wrapper">

                    <textarea
                        id="messageInput"
                        placeholder="Nhập câu hỏi hoặc dán kết quả kiểm tra mạng..."
                        rows="2"
                        maxlength="4000"
                        aria-label="Nội dung tin nhắn"
                    ></textarea>

                    <button class="send-button"
                            id="sendButton"
                            aria-label="Gửi tin nhắn">

                        <svg width="22" height="22"
                             viewBox="0 0 24 24"
                             fill="none"
                             stroke="currentColor"
                             stroke-width="2">

                            <path d="M12 19V5"/>

                            <path d="M5 12l7-7 7 7"/>

                        </svg>

                    </button>

                </div>

            </div>

            <div class="input-meta">

                <span>
                    Enter để gửi • Shift + Enter để xuống dòng
                </span>

                <span id="characterCount">
                    0/4000
                </span>

            </div>

            <footer class="footer">

                NetAI có thể đưa ra kết quả chưa chính xác.
                Hãy kiểm tra trước khi thay đổi cấu hình mạng.

            </footer>

        </div>

    </main>

</div>


<!-- CHATBOT LOGIC -->

<script src="chatbot.js?v=3"></script>


<!-- UI INTERACTIONS -->

<script>

document.addEventListener("DOMContentLoaded", function () {

    const sidebar = document.getElementById("sidebar");

    const menuToggle = document.getElementById("menuToggle");

    const overlay = document.getElementById("sidebarOverlay");

    const messageInput = document.getElementById("messageInput");

    const sendButton = document.getElementById("sendButton");

    const chatBox = document.getElementById("chatBox");

    const welcomeScreen = document.getElementById("welcomeScreen");

    const characterCount = document.getElementById("characterCount");

    const newChatButton = document.getElementById("newChatButton");


    // SIDEBAR

    function closeSidebar() {

        sidebar.classList.remove("open");

        overlay.classList.remove("show");

        menuToggle.setAttribute(
            "aria-expanded",
            "false"
        );

    }

    menuToggle.addEventListener("click", function () {

        const opened = sidebar.classList.toggle("open");

        overlay.classList.toggle("show", opened);

        menuToggle.setAttribute(
            "aria-expanded",
            String(opened)
        );

    });

    overlay.addEventListener("click", closeSidebar);


    // NEW CONVERSATION

    newChatButton.addEventListener("click", function () {

        if (sendButton.disabled) {

            alert(
                "NetAI đang xử lý câu hỏi. Vui lòng đợi kết quả."
            );

            return;

        }

        const confirmed = confirm(
            "Bắt đầu cuộc trò chuyện mới? Lịch sử đã lưu vẫn được giữ lại."
        );

        if (confirmed) {

            window.location.href = "index.php";

        }

    });


    // SUGGESTED QUESTIONS

    document.querySelectorAll(".suggestion-card")
        .forEach(function (button) {

            button.addEventListener("click", function () {

                if (sendButton.disabled) {
                    return;
                }

                messageInput.value = button.dataset.prompt;

                updateInput();

                messageInput.focus();

            });

        });


    // CHARACTER COUNT

    function updateInput() {

        characterCount.textContent =
            messageInput.value.length + "/4000";

        messageInput.style.height = "auto";

        messageInput.style.height =
            Math.min(messageInput.scrollHeight, 180) + "px";

    }

    messageInput.addEventListener(
        "input",
        updateInput
    );


    // HIDE WELCOME WHEN CHAT STARTS

    const observer = new MutationObserver(function () {

        if (chatBox.querySelector(".user-message")) {

            if (welcomeScreen) {
                welcomeScreen.remove();
            }

        }

        updateInput();

    });

    observer.observe(chatBox, {
        childList: true
    });

    updateInput();


    // ===================================
    // AI ONLINE / OFFLINE STATUS
    // ===================================

    const aiStatus = document.getElementById("aiStatus");

    const aiStatusText = document.getElementById("aiStatusText");

    const statusLabels = {

        online: "AI Online",

        offline: "AI Offline",

        not_ready: "AI chưa sẵn sàng",

        unknown: "Chưa xác định"

    };


    function showAIStatus(status) {

        if (
            !Object.prototype.hasOwnProperty.call(
                statusLabels,
                status
            )
        ) {
            status = "unknown";
        }

        aiStatus.dataset.status = status;

        aiStatusText.textContent =
            statusLabels[status];

    }


    async function checkAIStatus() {

        // Không kiểm tra khi đang xử lý câu hỏi.

        if (!document.hidden && !sendButton.disabled) {

            const controller = new AbortController();

            const timeout = setTimeout(
                () => controller.abort(),
                5000
            );

            try {

                const response = await fetch(
                    "ai_status.php",
                    {
                        credentials: "same-origin",
                        cache: "no-store",
                        signal: controller.signal
                    }
                );

                if (!response.ok) {
                    throw new Error("Health request failed");
                }

                const data = await response.json();

                showAIStatus(data.status);

            } catch (error) {

                showAIStatus("unknown");

            } finally {

                clearTimeout(timeout);

            }

        }

        // Kiểm tra lại sau 10 giây.

        setTimeout(checkAIStatus, 10000);

    }

    checkAIStatus();

});

</script>

</body>

</html>
