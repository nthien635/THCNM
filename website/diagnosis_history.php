
<?php

session_start();

if (!isset($_SESSION["user_id"])) {
    header("Location: login.php");
    exit;
}

header("Cache-Control: no-store");

require_once "database.php";

$userId = (int) $_SESSION["user_id"];

$fullName = $_SESSION["full_name"] ?? "Người dùng";

$histories = [];
$errorMessage = "";

function escapeHtml($value) {

    return htmlspecialchars(
        (string) $value,
        ENT_QUOTES | ENT_SUBSTITUTE,
        "UTF-8"
    );

}

try {

    $sql = $conn->prepare(
        "SELECT id, problem, diagnosis, solution, created_at
         FROM diagnosis_history
         WHERE user_id = ?
         ORDER BY created_at DESC, id DESC"
    );

    $sql->execute([$userId]);

    $histories = $sql->fetchAll(PDO::FETCH_ASSOC);

} catch (PDOException $e) {

    error_log($e->getMessage());

    $errorMessage = "Không thể tải lịch sử chẩn đoán.";

}

?>

<!DOCTYPE html>
<html lang="vi">

<head>

    <meta charset="UTF-8">

    <meta name="viewport"
          content="width=device-width, initial-scale=1.0">

    <title>Lịch sử chẩn đoán - NetAI</title>

    <link rel="stylesheet" href="history.css?v=1">

</head>

<body>

<div class="app-layout">

    <!-- SIDEBAR -->

    <aside class="sidebar" id="sidebar">

        <a href="index.php" class="brand">

            <div class="brand-icon">

                <svg viewBox="0 0 24 24"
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

        </a>

        <a href="index.php" class="new-chat-button">

            <span>+</span>

            Cuộc trò chuyện mới

        </a>

        <div class="menu-label">
            KHÔNG GIAN LÀM VIỆC
        </div>

        <nav class="navigation">

            <a href="index.php" class="nav-item">

                <svg viewBox="0 0 24 24">
                    <path d="M21 11.5a8.5 8.5 0 0 1-8.5 8.5
                    H10l-7 2 2-6a8.5 8.5 0 1 1 16-4.5z"/>
                </svg>

                Trò chuyện

            </a>

            <a href="history.php" class="nav-item">

                <svg viewBox="0 0 24 24">
                    <circle cx="12" cy="12" r="9"/>
                    <path d="M12 7v5l3 2"/>
                </svg>

                Lịch sử trò chuyện

            </a>

            <a href="diagnosis_history.php"
               class="nav-item active"
               aria-current="page">

                <svg viewBox="0 0 24 24">
                    <rect x="5" y="4"
                          width="14" height="17" rx="2"/>
                    <path d="M9 4V2h6v2"/>
                    <path d="M8 10h8M8 14h8M8 18h5"/>
                </svg>

                Lịch sử chẩn đoán

            </a>

        </nav>

        <div class="menu-label">HỆ THỐNG</div>

        <div class="system-card">

            <strong>NetAI Local</strong>

            <p>Mô hình AI cục bộ</p>

            <div class="technology-tags">
                <span>LLM</span>
                <span>LoRA</span>
                <span>RAG</span>
            </div>

        </div>

        <div class="sidebar-footer">

            <div class="user-profile">

                <div class="user-avatar">U</div>

                <div class="user-info">

                    <strong><?= escapeHtml($fullName) ?></strong>

                    <span>Tài khoản NetAI</span>

                </div>

            </div>

            <a href="logout.php" class="logout-button">

                <svg viewBox="0 0 24 24">
                    <path d="M10 17l5-5-5-5M15 12H3"/>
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

    <!-- MAIN -->

    <main class="main-panel">

        <header class="topbar">

            <div class="topbar-left">

                <button id="menuToggle"
                        class="menu-toggle"
                        aria-label="Mở menu"
                        aria-expanded="false">
                    ☰
                </button>

                <div>

                    <h2>Lịch sử chẩn đoán</h2>

                    <p>Kết quả phân tích và hướng khắc phục sự cố</p>

                </div>

            </div>

            <a href="index.php" class="back-button">

                Quay lại chatbot

            </a>

        </header>

        <div class="history-main">

            <div class="page-content">

                <!-- HEADING -->

                <div class="page-heading">

                    <span class="eyebrow">

                        HỒ SƠ CHẨN ĐOÁN

                    </span>

                    <h1>Lịch sử chẩn đoán</h1>

                    <p>

                        Xem lại kết quả kiểm tra mạng,
                        phân tích nguyên nhân và hướng khắc phục.

                    </p>

                </div>

                <!-- STATISTICS -->

                <div class="stat-grid">

                    <div class="stat-card">

                        <span>Bản ghi chẩn đoán</span>

                        <strong>
                            <?= count($histories) ?>
                        </strong>

                    </div>

                    <div class="stat-card">

                        <span>Phạm vi dữ liệu</span>

                        <strong class="stat-text">

                            Tài khoản cá nhân

                        </strong>

                    </div>

                    <div class="stat-card">

                        <span>Hệ thống</span>

                        <strong class="stat-text">

                            Diagnosis Engine

                        </strong>

                    </div>

                </div>

                <!-- SEARCH -->

                <div class="search-bar">

                    <svg viewBox="0 0 24 24">

                        <circle cx="10.5"
                                cy="10.5" r="6.5"/>

                        <path d="M16 16l5 5"/>

                    </svg>

                    <input type="search"
                           id="historySearch"
                           placeholder="Tìm kiếm sự cố, IP, DNS..."
                           aria-label="Tìm kiếm chẩn đoán">

                    <span id="resultCount">

                        <?= count($histories) ?> bản ghi

                    </span>

                </div>

                <!-- DIAGNOSIS HISTORY -->

                <?php if ($errorMessage !== ""): ?>

                    <div class="error-box" role="alert">

                        <?= escapeHtml($errorMessage) ?>

                    </div>

                <?php elseif (empty($histories)): ?>

                    <div class="empty-state">

                        <div class="empty-icon">▤</div>

                        <h3>Chưa có lịch sử chẩn đoán</h3>

                        <p>

                            Kết quả chẩn đoán mạng của bạn
                            sẽ xuất hiện tại đây.

                        </p>

                        <a href="index.php"
                           class="primary-button">

                            Bắt đầu chẩn đoán

                        </a>

                    </div>

                <?php else: ?>

                    <div class="history-list"
                         id="historyList">

                        <?php foreach ($histories as $item): ?>

                            <article class="history-card diagnosis-card">

                                <div class="record-header">

                                    <span class="record-type">

                                        CHẨN ĐOÁN #<?= escapeHtml($item["id"]) ?>

                                    </span>

                                    <time class="record-time">

                                        <?= escapeHtml($item["created_at"]) ?>

                                    </time>

                                </div>

                                <div class="problem-section">

                                    <span class="section-caption">

                                        VẤN ĐỀ MẠNG

                                    </span>

                                    <h3><?= escapeHtml($item["problem"]) ?></h3>

                                </div>

                                <div class="diagnosis-section">

                                    <div class="section-heading">

                                        <svg viewBox="0 0 24 24">

                                            <circle cx="10.5"
                                                    cy="10.5" r="6.5"/>

                                            <path d="M16 16l5 5"/>

                                        </svg>

                                        Kết quả chẩn đoán

                                    </div>

                                    <div class="response-text"><?= escapeHtml($item["diagnosis"] ?? "") ?></div>

                                </div>

                                <div class="solution-section">

                                    <div class="section-heading">

                                        <svg viewBox="0 0 24 24">

                                            <path d="M4 12l5 5L20 6"/>

                                        </svg>

                                        Hướng dẫn khắc phục

                                    </div>

                                    <div class="response-text"><?= escapeHtml($item["solution"] ?? "") ?></div>

                                </div>

                            </article>

                        <?php endforeach; ?>

                    </div>

                    <div class="empty-state"
                         id="noResults"
                         hidden>

                        <h3>Không tìm thấy kết quả</h3>

                        <p>Hãy thử từ khóa khác.</p>

                    </div>

                <?php endif; ?>

                <footer class="page-footer">

                    NetAI • Kết quả chẩn đoán cần được
                    đối chiếu với tình trạng mạng thực tế.

                </footer>

            </div>

        </div>

    </main>

</div>

<script>

const sidebar = document.getElementById("sidebar");
const overlay = document.getElementById("sidebarOverlay");
const menuToggle = document.getElementById("menuToggle");

menuToggle.addEventListener("click", function () {

    const opened = sidebar.classList.toggle("open");

    overlay.classList.toggle("show", opened);

    menuToggle.setAttribute("aria-expanded", String(opened));

});

overlay.addEventListener("click", function () {

    sidebar.classList.remove("open");

    overlay.classList.remove("show");

    menuToggle.setAttribute("aria-expanded", "false");

});

const search = document.getElementById("historySearch");
const cards = document.querySelectorAll(".history-card");
const resultCount = document.getElementById("resultCount");
const noResults = document.getElementById("noResults");

function normalizeText(value) {

    return value.toLowerCase()
        .normalize("NFD")
        .replace(/[\u0300-\u036f]/g, "")
        .replace(/đ/g, "d")
        .trim();

}

search.addEventListener("input", function () {

    const keyword = normalizeText(search.value);

    let visible = 0;

    cards.forEach(function (card) {

        const content = normalizeText(card.textContent);

        const matched = content.includes(keyword);

        card.hidden = !matched;

        if (matched) {
            visible++;
        }

    });

    resultCount.textContent = visible + " bản ghi";

    if (noResults) {
        noResults.hidden = visible !== 0;
    }

});

</script>

</body>

</html>
