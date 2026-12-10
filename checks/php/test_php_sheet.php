<?php

require __DIR__ . '/sheet_tests_php.php';
require __DIR__ . '/suite_runner.php';

$phase = isset($argv[2]) ? (int) $argv[2] : 1;
$names = array_keys(sheet_tests_p1());
if ($phase >= 2) {
    $names = array_merge($names, array_keys(sheet_tests_p2()));
}
echo json_encode(run_named_tests($names, $argv[1], __DIR__ . '/php_single.php'));
