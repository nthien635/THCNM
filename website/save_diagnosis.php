<?php
ob_start();
ini_set('display_errors', '0');
ini_set('log_errors', '1');
session_start();
header('Content-Type: application/json; charset=utf-8');
function respond($ok, $message, $status = 200) {
    if (ob_get_level()) ob_clean();
    http_response_code($status);
    echo json_encode(['success' => $ok, 'message' => $message], JSON_UNESCAPED_UNICODE | JSON_INVALID_UTF8_SUBSTITUTE);
    exit;
}
$userId = filter_var($_SESSION['user_id'] ?? null, FILTER_VALIDATE_INT);
if (!$userId || $userId < 1) respond(false, 'Vui lòng đăng nhập.', 401);
if ($_SERVER['REQUEST_METHOD'] !== 'POST') respond(false, 'Phương thức không hợp lệ.', 405);
$values = [];
foreach (['problem', 'diagnosis', 'solution'] as $field) {
    $value = $_POST[$field] ?? null;
    if (!is_string($value) || !mb_check_encoding($value, 'UTF-8') || trim($value) === '' || strlen($value) > 60000) respond(false, 'Dữ liệu không hợp lệ.', 400);
    $values[] = trim($value);
}
if (mb_strlen($values[0], 'UTF-8') > 255 || $values[1] === $values[2]) respond(false, 'Dữ liệu chẩn đoán không hợp lệ.', 400);
// Optional request ID for backward compatibility with cached JavaScript.
$requestId = $_POST['request_id'] ?? '';
if (!is_string($requestId) || ($requestId !== '' && !preg_match('/^[a-f0-9]{32}$/D', $requestId))) respond(false, 'Mã yêu cầu không hợp lệ.', 400);
$key = 'netai_saved_diagnosis_history_' . $userId;
$seen = $_SESSION[$key] ?? [];
$fingerprint = hash('sha256', serialize($values));
if ($requestId !== '' && isset($seen[$requestId])) {
    if ($seen[$requestId] !== $fingerprint) respond(false, 'Mã yêu cầu đã được sử dụng.', 409);
    respond(true, 'Yêu cầu đã được lưu trước đó.');
}
try {
    require_once __DIR__ . '/database.php';
    $sql = 'INSERT INTO diagnosis_history (user_id, problem, diagnosis, solution) VALUES (?, ?, ?, ?)';
    $params = array_merge([$userId], $values);
    if ($conn instanceof PDO) {
        $stmt = $conn->prepare($sql);
        if (!$stmt || !$stmt->execute($params)) throw new RuntimeException('Insert failed');
    } elseif ($conn instanceof mysqli) {
        $stmt = $conn->prepare($sql);
        if (!$stmt || !$stmt->bind_param('isss', ...$params) || !$stmt->execute()) throw new RuntimeException('Insert failed');
        $stmt->close();
    } else { throw new RuntimeException('Database unavailable'); }
    if ($requestId !== '') {
        $seen[$requestId] = $fingerprint;
        $_SESSION[$key] = array_slice($seen, -128, null, true);
    }
    session_write_close();
    respond(true, 'Đã lưu thành công.');
} catch (Throwable $e) {
    error_log('NetAI diagnosis_history: ' . $e->getMessage());
    respond(false, 'Không thể lưu lịch sử.', 500);
}
