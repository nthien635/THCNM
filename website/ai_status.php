
<?php

ini_set('display_errors', '0');
ini_set('log_errors', '1');

header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store');

session_start(['read_and_close' => true]);


/* =========================================
   NETAI AI STATUS V1.1
========================================= */

function statusResponse($status, $code = 200)
{
    http_response_code($code);

    echo json_encode(
        ['status' => $status],
        JSON_UNESCAPED_UNICODE
    );

    exit;
}


/* AUTHENTICATION */

if (!isset($_SESSION['user_id'])) {

    statusResponse('unauthorized', 401);

}


/* REQUEST METHOD */

if ($_SERVER['REQUEST_METHOD'] !== 'GET') {

    header('Allow: GET');

    statusResponse('unknown', 405);

}


/* CHECK CURL */

if (!function_exists('curl_init')) {

    statusResponse('unknown', 503);

}


/* CHECK FASTAPI PORT */

$host = '127.0.0.1';

$port = 8000;

$socket = @fsockopen(
    $host,
    $port,
    $socketError,
    $socketMessage,
    1
);


/* FASTAPI PORT UNREACHABLE */

if ($socket === false) {

    error_log(
        'NetAI socket error: ' . $socketMessage
    );

    statusResponse('offline');

}

fclose($socket);


/* CHECK FASTAPI HEALTH */

$ch = curl_init(
    'http://127.0.0.1:8000/health'
);

curl_setopt_array($ch, [

    CURLOPT_RETURNTRANSFER => true,

    CURLOPT_CONNECTTIMEOUT_MS => 1000,

    CURLOPT_TIMEOUT_MS => 2500,

    CURLOPT_HTTPHEADER => [
        'Accept: application/json'
    ],

    CURLOPT_FOLLOWLOCATION => false

]);


/* EXECUTE REQUEST */

$body = curl_exec($ch);

$errno = curl_errno($ch);

$error = curl_error($ch);

$code = curl_getinfo(
    $ch,
    CURLINFO_HTTP_CODE
);

curl_close($ch);


/* CONNECTION ERROR */

if ($body === false) {

    error_log(
        'NetAI health error: ' . $error
    );

    if ($errno === CURLE_COULDNT_CONNECT) {

        statusResponse('offline');

    }

    statusResponse('unknown');

}


/* HTTP STATUS */

if ($code === 503) {

    statusResponse('not_ready');

}

if ($code !== 200) {

    statusResponse('unknown');

}


/* VALIDATE JSON */

$data = json_decode($body, true);

if (!is_array($data)) {

    statusResponse('unknown');

}


/* AI READY */

if (
    ($data['success'] ?? false) === true &&
    ($data['status'] ?? '') === 'ready' &&
    ($data['model_loaded'] ?? false) === true
) {

    statusResponse('online');

}


/* AI NOT READY */

statusResponse('not_ready');
