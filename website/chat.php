
<?php

ob_start();

ini_set('display_errors', '0');
ini_set('log_errors', '1');

session_start();

header('Content-Type: application/json; charset=utf-8');
header('X-NetAI-Version: local-api-1.3');


/* =========================================
   JSON RESPONSE
========================================= */

function sendResponse($data, $status = 200)
{
    if (ob_get_level() > 0) {
        ob_clean();
    }

    http_response_code($status);

    echo json_encode(
        $data,
        JSON_UNESCAPED_UNICODE |
        JSON_INVALID_UTF8_SUBSTITUTE
    );

    exit;
}


/* =========================================
   AUTHENTICATION
========================================= */

if (!isset($_SESSION['user_id'])) {

    sendResponse([
        'success' => false,
        'response' => 'Bạn cần đăng nhập để sử dụng NetAI.'
    ], 401);

}

$userKey = (string) $_SESSION['user_id'];


/* =========================================
   REQUEST VALIDATION
========================================= */

if ($_SERVER['REQUEST_METHOD'] !== 'POST') {

    sendResponse([
        'success' => false,
        'response' => 'Yêu cầu không hợp lệ. Vui lòng gửi tin nhắn từ trang NetAI.'
    ], 405);

}

$input = json_decode(
    file_get_contents('php://input'),
    true
);

if (!is_array($input)) {

    sendResponse([
        'success' => false,
        'response' => 'Dữ liệu yêu cầu không hợp lệ.'
    ], 400);

}

$message = $input['message'] ?? '';

if (!is_string($message)) {

    sendResponse([
        'success' => false,
        'response' => 'Nội dung tin nhắn không hợp lệ.'
    ], 400);

}

$message = trim($message);

if ($message === '') {

    sendResponse([
        'success' => false,
        'response' => 'Vui lòng nhập nội dung tin nhắn.'
    ], 400);

}

if (mb_strlen($message, 'UTF-8') > 4000) {

    sendResponse([
        'success' => false,
        'response' => 'Tin nhắn vượt quá giới hạn 4000 ký tự.'
    ], 400);

}


/* =========================================
   SHORT-TERM CHAT HISTORY
========================================= */

$history = $input['history'] ?? [];

$cleanHistory = [];

if (is_array($history)) {

    foreach ($history as $item) {

        if (!is_array($item)) {
            continue;
        }

        $role = $item['role'] ?? '';

        $content = $item['content']
            ?? $item['text']
            ?? '';

        if ($role === 'model') {
            $role = 'assistant';
        }

        if (!in_array(
            $role,
            ['user', 'assistant'],
            true
        )) {
            continue;
        }

        if (!is_string($content)) {
            continue;
        }

        $content = trim($content);

        if ($content === '') {
            continue;
        }

        $cleanHistory[] = [

            'role' => $role,

            'content' => mb_substr(
                $content,
                0,
                8000,
                'UTF-8'
            )

        ];

    }

}

$cleanHistory = array_slice(
    $cleanHistory,
    -6
);


/* =========================================
   CONVERSATION STATE MANAGER V2
========================================= */

$conversationId = $input['conversation_id'] ?? null;

if (
    !is_string($conversationId) ||
    !preg_match('/\A[a-f0-9]{32}\z/D', $conversationId)
) {

    sendResponse([
        'success' => false,
        'response' => 'Vui lòng tải lại trang NetAI.'
    ], 400);

}


/* USER SESSION ISOLATION */

if (
    ($_SESSION['netai_state_owner'] ?? null)
    !== $userKey
) {

    $_SESSION['netai_state_owner'] = $userKey;

    $_SESSION['netai_conversations'] = [];

}

$states = $_SESSION['netai_conversations'] ?? [];

$now = time();


/* REMOVE EXPIRED CONVERSATIONS */

foreach ($states as $id => $entry) {

    if (
        $now - ($entry['updated'] ?? 0)
        > 86400
    ) {

        unset($states[$id]);

    }

}


/* CURRENT CONVERSATION */

$entry = $states[$conversationId] ?? [

    'messages' => [],

    'updated' => $now

];

$evidence = array_slice(
    $entry['messages'],
    -64
);


/* =========================================
   PREPARE FASTAPI REQUEST
========================================= */

$payload = json_encode([

    'message' => $message,

    'history' => $cleanHistory,

    'diagnostic_history' => $evidence

], JSON_UNESCAPED_UNICODE |
   JSON_INVALID_UTF8_SUBSTITUTE
);


/* =========================================
   CURL CHECK
========================================= */

if (!function_exists('curl_init')) {

    sendResponse([
        'success' => false,
        'response' => 'Máy chủ web chưa bật thư viện cURL.'
    ], 500);

}

set_time_limit(130);


/* =========================================
   CONNECT TO FASTAPI
========================================= */

$ch = curl_init(
    'http://127.0.0.1:8000/chat'
);

curl_setopt_array($ch, [

    CURLOPT_POST => true,

    CURLOPT_RETURNTRANSFER => true,

    CURLOPT_HTTPHEADER => [

        'Content-Type: application/json; charset=utf-8',

        'Accept: application/json'

    ],

    CURLOPT_POSTFIELDS => $payload,

    CURLOPT_CONNECTTIMEOUT => 5,

    CURLOPT_TIMEOUT => 120

]);


/* EXECUTE REQUEST */

$response = curl_exec($ch);

$error = curl_error($ch);

$curlErrno = curl_errno($ch);

$httpCode = curl_getinfo(
    $ch,
    CURLINFO_HTTP_CODE
);

curl_close($ch);


/* =========================================
   CONNECTION ERROR HANDLING
========================================= */

if ($response === false) {

    error_log(
        'NetAI cURL error: ' . $error
    );

    sendResponse([

        'success' => false,

        'response' =>
            $curlErrno === CURLE_OPERATION_TIMEDOUT

            ? 'Máy chủ AI phản hồi quá thời gian cho phép. Vui lòng thử lại.'

            : 'Không thể kết nối máy chủ AI. Vui lòng kiểm tra FastAPI và thử lại.'

    ], 503);

}


/* HTTP ERROR */

if ($httpCode !== 200) {

    error_log(
        'NetAI HTTP error: ' . $httpCode
    );

    sendResponse([

        'success' => false,

        'response' => 'Máy chủ AI chưa xử lý được yêu cầu. Vui lòng thử lại.'

    ], 502);

}


/* =========================================
   VALIDATE FASTAPI RESPONSE
========================================= */

$data = json_decode(
    $response,
    true
);

if (
    !is_array($data) ||
    json_last_error() !== JSON_ERROR_NONE
) {

    sendResponse([

        'success' => false,

        'response' => 'Phản hồi từ máy chủ AI không hợp lệ.'

    ], 502);

}

if (
    ($data['success'] ?? false) !== true ||

    !isset($data['response']) ||

    !is_string($data['response']) ||

    trim($data['response']) === ''
) {

    sendResponse([

        'success' => false,

        'response' => 'Máy chủ AI chưa trả về câu trả lời hợp lệ.'

    ], 502);

}


/* =========================================
   SAVE CONVERSATION STATE
========================================= */

// Chỉ lưu trạng thái khi AI trả lời thành công.

$evidence[] = $message;

$states[$conversationId] = [

    'messages' => array_slice(
        $evidence,
        -64
    ),

    'updated' => time()

];


/* SORT CONVERSATIONS */

uasort(
    $states,
    function ($a, $b) {

        return $b['updated']
            <=> $a['updated'];

    }
);


/* KEEP CURRENT CONVERSATION FIRST */

$current = $states[$conversationId];

unset($states[$conversationId]);


/* MAXIMUM 8 CONVERSATIONS */

$_SESSION['netai_conversations'] = array_slice(

    [$conversationId => $current] + $states,

    0,

    8,

    true

);

session_write_close();


/* =========================================
   RETURN SUCCESSFUL RESPONSE
========================================= */

sendResponse([

    'success' => true,

    'response' => $data['response'],

    'model' => $data['model']
        ?? 'NetAI-LoRA-v2',

    'sources' => $data['sources']
        ?? [],

    'fallback_used' => $data['fallback_used']
        ?? false,

    'validation_passed' => $data['validation_passed']
        ?? null,

    'performance' => $data['performance']
        ?? []

]);
