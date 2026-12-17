<?php

require __DIR__ . '/invoice_tests_php.php';
require __DIR__ . '/suite_runner.php';

echo json_encode(run_named_tests(array_keys(invoice_tests()), $argv[1], __DIR__ . '/invoice_single.php'));
