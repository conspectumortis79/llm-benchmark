<?php

ini_set('display_errors', '0');
error_reporting(E_ALL & ~E_DEPRECATED);

require $argv[1];
require __DIR__ . '/sheet_tests_php.php';
require __DIR__ . '/single_runner.php';

run_single_test(sheet_tests_p1() + sheet_tests_p2() + sheet_bug_probes(), $argv[2]);
