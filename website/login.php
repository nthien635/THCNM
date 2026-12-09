
<?php

session_start();

require_once "database.php";

if (isset($_SESSION["user_id"])) {
    header("Location: index.php");
    exit;
}

$error = "";
$success = "";
$username = "";

if (
    isset($_GET["registered"]) &&
    $_GET["registered"] === "1"
) {
    $success = "Đăng ký thành công. Vui lòng đăng nhập.";
}

if ($_SERVER["REQUEST_METHOD"] === "POST") {

    $username = trim(
        is_string($_POST["username"] ?? null)
        ? $_POST["username"]
        : ""
    );

    $password = is_string($_POST["password"] ?? null)
        ? $_POST["password"]
        : "";

    if ($username === "" || $password === "") {

        $error = "Vui lòng nhập đầy đủ thông tin.";

    } else {

        try {

            $sql = $conn->prepare(
                "SELECT id, username, password, full_name, role
                 FROM users
                 WHERE username = ?
                 LIMIT 1"
            );

            $sql->execute([$username]);

            $user = $sql->fetch(PDO::FETCH_ASSOC);

            if (
                !$user ||
                !password_verify(
                    $password,
                    $user["password"]
                )
            ) {

                $error = "Tên đăng nhập hoặc mật khẩu không chính xác.";

            } else {

                session_regenerate_id(true);

                $_SESSION["user_id"] = $user["id"];

                $_SESSION["username"] = $user["username"];

                $_SESSION["full_name"] = $user["full_name"];

                $_SESSION["role"] = $user["role"];

                header("Location: index.php");

                exit;

            }

        } catch (PDOException $e) {

            error_log($e->getMessage());

            $error = "Hệ thống đang gặp sự cố. Vui lòng thử lại.";

        }

    }

}

?>

<!DOCTYPE html>
<html lang="vi">

<head>

    <meta charset="UTF-8">

    <meta name="viewport"
          content="width=device-width, initial-scale=1.0">

    <title>Đăng nhập - NetAI</title>

    <link rel="stylesheet" href="login.css?v=3">

</head>

<body>

<div class="auth-layout">

    <!-- LEFT BRAND PANEL -->

    <section class="brand-panel">

        <div class="network-decoration"></div>

        <div class="brand-content">

            <div class="brand-logo">

                <svg width="48"
                     height="48"
                     viewBox="0 0 24 24"
                     fill="none"
                     stroke="currentColor"
                     stroke-width="1.6">

                    <circle cx="12" cy="5" r="3"/>

                    <circle cx="5" cy="19" r="3"/>

                    <circle cx="19" cy="19" r="3"/>

                    <path d="M10.5 8L6.5 16"/>

                    <path d="M13.5 8L17.5 16"/>

                    <path d="M8 19H16"/>

                </svg>

            </div>

            <h1>NetAI</h1>

            <div class="brand-subtitle">
                NETWORK ASSISTANT
            </div>

            <p class="brand-description">

                Trợ lý AI hỗ trợ sinh viên chẩn đoán
                và hướng dẫn khắc phục sự cố mạng máy tính.

            </p>

            <div class="technology-tags">

                <span>LLM</span>

                <span>LoRA</span>

                <span>RAG</span>

            </div>

            <div class="feature-list">

                <div>
                    <span class="feature-check">✓</span>
                    Phân tích cấu hình mạng
                </div>

                <div>
                    <span class="feature-check">✓</span>
                    Chẩn đoán sự cố bằng AI
                </div>

                <div>
                    <span class="feature-check">✓</span>
                    Hướng dẫn khắc phục từng bước
                </div>

            </div>

        </div>

        <div class="brand-footer">

            NetAI • Network Diagnosis System

        </div>

    </section>


    <!-- RIGHT LOGIN PANEL -->

    <main class="form-panel">

        <div class="auth-box">

            <div class="mobile-brand">

                <span class="mobile-logo">◉</span>

                NetAI

            </div>

            <div class="auth-heading">

                <span class="auth-eyebrow">
                    TÀI KHOẢN NETAI
                </span>

                <h2>Đăng nhập</h2>

                <p>Chào mừng bạn quay trở lại NetAI.</p>

            </div>


            <?php if ($success !== ""): ?>

                <div class="alert success"
                     role="status">

                    <?= htmlspecialchars(
                        $success,
                        ENT_QUOTES,
                        "UTF-8"
                    ) ?>

                </div>

            <?php endif; ?>


            <?php if ($error !== ""): ?>

                <div class="alert error"
                     role="alert">

                    <?= htmlspecialchars(
                        $error,
                        ENT_QUOTES,
                        "UTF-8"
                    ) ?>

                </div>

            <?php endif; ?>


            <form method="POST"
                  action="login.php"
                  class="auth-form">

                <!-- USERNAME -->

                <div class="form-group">

                    <label for="username">
                        Tên đăng nhập
                    </label>

                    <div class="input-wrapper">

                        <svg class="input-icon"
                             viewBox="0 0 24 24">

                            <circle cx="12" cy="8" r="4"/>

                            <path d="M4 21v-2a8 8 0 0 1 16 0v2"/>

                        </svg>

                        <input
                            type="text"
                            name="username"
                            id="username"
                            value="<?= htmlspecialchars(
                                $username,
                                ENT_QUOTES,
                                "UTF-8"
                            ) ?>"
                            placeholder="Nhập tên đăng nhập"
                            autocomplete="username"
                            required
                        >

                    </div>

                </div>


                <!-- PASSWORD -->

                <div class="form-group">

                    <label for="password">
                        Mật khẩu
                    </label>

                    <div class="input-wrapper password-wrapper">

                        <svg class="input-icon"
                             viewBox="0 0 24 24">

                            <rect x="4"
                                  y="10"
                                  width="16"
                                  height="11"
                                  rx="2"/>

                            <path d="M8 10V7a4 4 0 0 1 8 0v3"/>

                        </svg>

                        <input
                            type="password"
                            name="password"
                            id="password"
                            placeholder="Nhập mật khẩu"
                            autocomplete="current-password"
                            required
                        >

                        <button
                            type="button"
                            class="password-toggle"
                            data-target="password"
                            aria-label="Hiện mật khẩu"
                            aria-pressed="false"
                        >
                            Hiện
                        </button>

                    </div>

                </div>


                <button type="submit"
                        class="submit-button">

                    Đăng nhập

                    <span>→</span>

                </button>

            </form>


            <div class="auth-link">

                Chưa có tài khoản?

                <a href="register.php">
                    Đăng ký ngay
                </a>

            </div>

            <div class="auth-footer">

                NetAI – Trợ lý chẩn đoán mạng máy tính

            </div>

        </div>

    </main>

</div>


<script>

document.querySelectorAll(".password-toggle").forEach(function(button) {

    button.addEventListener("click", function() {

        const input = document.getElementById(
            button.dataset.target
        );

        const visible = input.type === "password";

        input.type = visible ? "text" : "password";

        button.textContent = visible ? "Ẩn" : "Hiện";

        button.setAttribute(
            "aria-label",
            visible ? "Ẩn mật khẩu" : "Hiện mật khẩu"
        );

        button.setAttribute(
            "aria-pressed",
            String(visible)
        );

    });

});

</script>

</body>

</html>
