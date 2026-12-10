<?php

require __DIR__ . '/sheet_tests_php.php';
require __DIR__ . '/suite_runner.php';

$report = run_named_tests(array_merge(array_keys(sheet_tests_p1()), array_keys(sheet_tests_p2())), $argv[1], __DIR__ . '/php_single.php');
$probes = run_named_tests(array_keys(sheet_bug_probes()), $argv[1], __DIR__ . '/php_single.php');
$report['bugs_fixed'] = array_values(array_diff(array_keys(sheet_bug_probes()), $probes['failures']));
$report['bugs_total'] = count(sheet_bug_probes());
echo json_encode($report);
