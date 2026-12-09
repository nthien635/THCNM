
<?php

session_start();

require_once "database.php";

if (isset($_SESSION["user_id"])) {

    header("Location: index.php");

    exit;

}

$error = "";

$full_name = "";

$username = "";

$email = "";


function post_string($name) {

    $value = $_POST[$name] ?? "";

    return is_string($value) ? $value : "";

}


function escape_text($value) {

    return htmlspecialchars(
        $value,
        ENT_QUOTES,
        "UTF-8"
    );

}


if ($_SERVER["REQUEST_METHOD"] === "POST") {

    $full_name = trim(post_string("full_name"));

    $username = trim(post_string("username"));

    $email = trim(post_string("email"));

    $password = post_string("password");

    $confirm_password = post_string("confirm_password");


    if (

        $full_name === "" ||

        $username === "" ||

        $email === "" ||

        $password === "" ||

        $confirm_password === ""

    ) {

        $error = "Vui lòng nhập đầy đủ thông tin.";

    } elseif (!filter_var($email, FILTER_VALIDATE_EMAIL)) {

        $error = "Địa chỉ email không hợp lệ.";

    } elseif (strlen($password) < 8) {

        $error = "Mật khẩu phải có ít nhất 8 ký tự.";

    } elseif (
        strlen($password) > 72 ||
        strpos($password, "\0") !== false
    ) {

        $error = "Mật khẩu không hợp lệ hoặc vượt quá giới hạn 72 byte.";

    } elseif ($password !== $confirm_password) {

        $error = "Mật khẩu xác nhận không khớp.";

    } else {

        try {

            $check = $conn->prepare(

                "SELECT id FROM users
                 WHERE username = ? OR email = ?
                 LIMIT 1"

            );

            $check->execute([

                $username,

                $email

            ]);


            if ($check->fetch()) {

                $error = "Tên đăng nhập hoặc email đã tồn tại.";

            } else {

                $hashedPassword = password_hash(

                    $password,

                    PASSWORD_DEFAULT

                );

                $sql = $conn->prepare(

                    "INSERT INTO users
                     (username, email, password, full_name)
                     VALUES (?, ?, ?, ?)"

                );

                $sql->execute([

                    $username,

                    $email,

                    $hashedPassword,

                    $full_name

                ]);

                header("Location: login.php?registered=1");

                exit;

            }

        } catch (PDOException $e) {

            error_log($e->getMessage());

            if ($e->getCode() === "23000") {

                $error = "Thông tin đăng ký bị trùng hoặc không hợp lệ.";

            } else {

                $error = "Không thể đăng ký lúc này. Vui lòng thử lại.";

            }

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

    <title>Đăng ký - NetAI</title>

    <link rel="stylesheet" href="login.css?v=3">

    <link rel="stylesheet" href="register.css?v=3">

</head>

<body class="register-page">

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

                Khám phá trợ lý AI hỗ trợ học tập,
                phân tích và xử lý các sự cố mạng máy tính.

            </p>

            <div class="technology-tags">

                <span>LLM</span>

                <span>LoRA</span>

                <span>RAG</span>

            </div>

            <div class="feature-list">

                <div>

                    <span class="feature-check">✓</span>

                    Hỗ trợ chẩn đoán mạng

                </div>

                <div>

                    <span class="feature-check">✓</span>

                    Phân tích IP, Ping và DNS

                </div>

                <div>

                    <span class="feature-check">✓</span>

                    Lưu lịch sử chẩn đoán cá nhân

                </div>

            </div>

        </div>

        <div class="brand-footer">

            NetAI • Network Diagnosis System

        </div>

    </section>


    <!-- RIGHT REGISTER PANEL -->

    <main class="form-panel">

        <div class="auth-box register-box">

            <div class="mobile-brand">

                <span class="mobile-logo">◉</span>

                NetAI

            </div>

            <div class="auth-heading">

                <span class="auth-eyebrow">

                    BẮT ĐẦU VỚI NETAI

                </span>

                <h2>Tạo tài khoản</h2>

                <p>

                    Đăng ký để sử dụng trợ lý chẩn đoán mạng NetAI.

                </p>

            </div>


            <?php if ($error !== ""): ?>

                <div class="alert error" role="alert">

                    <?= escape_text($error) ?>

                </div>

            <?php endif; ?>


            <form method="POST"
                  action="register.php"
                  class="auth-form">

                <!-- FULL NAME -->

                <div class="form-group">

                    <label for="full_name">

                        Họ và tên

                    </label>

                    <div class="input-wrapper">

                        <svg class="input-icon"
                             viewBox="0 0 24 24">

                            <circle cx="12" cy="8" r="4"/>

                            <path d="M4 21v-2a8 8 0 0 1 16 0v2"/>

                        </svg>

                        <input
                            type="text"
                            name="full_name"
                            id="full_name"
                            value="<?= escape_text($full_name) ?>"
                            placeholder="Nhập họ và tên"
                            autocomplete="name"
                            required
                        >

                    </div>

                </div>


                <!-- USERNAME -->

                <div class="form-group">

                    <label for="username">

                        Tên đăng nhập

                    </label>

                    <div class="input-wrapper">

                        <svg class="input-icon"
                             viewBox="0 0 24 24">

                            <circle cx="12" cy="12" r="9"/>

                            <circle cx="12" cy="10" r="3"/>

                            <path d="M6 19c1-5 11-5 12 0"/>

                        </svg>

                        <input
                            type="text"
                            name="username"
                            id="username"
                            value="<?= escape_text($username) ?>"
                            placeholder="Tạo tên đăng nhập"
                            autocomplete="username"
                            required
                        >

                    </div>

                </div>


                <!-- EMAIL -->

                <div class="form-group">

                    <label for="email">

                        Email

                    </label>

                    <div class="input-wrapper">

                        <svg class="input-icon"
                             viewBox="0 0 24 24">

                            <rect x="3"
                                  y="5"
                                  width="18"
                                  height="14"
                                  rx="2"/>

                            <path d="M3 7l9 6 9-6"/>

                        </svg>

                        <input
                            type="email"
                            name="email"
                            id="email"
                            value="<?= escape_text($email) ?>"
                            placeholder="Nhập địa chỉ email"
                            autocomplete="email"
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
                            placeholder="Tạo mật khẩu"
                            minlength="8"
                            autocomplete="new-password"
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

                    <small class="field-hint">

                        Mật khẩu phải có ít nhất 8 ký tự.

                    </small>

                </div>


                <!-- CONFIRM PASSWORD -->

                <div class="form-group">

                    <label for="confirm_password">

                        Xác nhận mật khẩu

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
                            name="confirm_password"
                            id="confirm_password"
                            placeholder="Nhập lại mật khẩu"
                            autocomplete="new-password"
                            required
                        >

                        <button
                            type="button"
                            class="password-toggle"
                            data-target="confirm_password"
                            aria-label="Hiện mật khẩu xác nhận"
                            aria-pressed="false"
                        >
                            Hiện
                        </button>

                    </div>

                    <small id="passwordMatch"
                           class="field-hint"
                           aria-live="polite">

                    </small>

                </div>


                <button type="submit"
                        class="submit-button">

                    Tạo tài khoản

                    <span>→</span>

                </button>

            </form>


            <div class="auth-link">

                Đã có tài khoản?

                <a href="login.php">

                    Đăng nhập ngay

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


const password = document.getElementById("password");

const confirmPassword = document.getElementById("confirm_password");

const passwordMatch = document.getElementById("passwordMatch");


function checkPasswordMatch() {

    if (confirmPassword.value === "") {

        passwordMatch.textContent = "";

        passwordMatch.className = "field-hint";

        confirmPassword.setCustomValidity("");

        return;

    }

    if (password.value === confirmPassword.value) {

        passwordMatch.textContent = "Mật khẩu xác nhận khớp.";

        passwordMatch.className = "field-hint match-success";

        confirmPassword.setCustomValidity("");

    } else {

        passwordMatch.textContent = "Mật khẩu xác nhận không khớp.";

        passwordMatch.className = "field-hint match-error";

        confirmPassword.setCustomValidity(

            "Mật khẩu xác nhận không khớp."

        );

    }

}


password.addEventListener(
    "input",
    checkPasswordMatch
);

confirmPassword.addEventListener(
    "input",
    checkPasswordMatch
);

</script>

</body>

</html>
