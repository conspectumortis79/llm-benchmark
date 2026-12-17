<?php

function run_single_test(array $tests, string $name): void
{
    if (!isset($tests[$name])) {
        echo json_encode(['ok' => false, 'error' => 'unknown test ' . $name]);
        exit(0);
    }
    try {
        $tests[$name]();
        echo json_encode(['ok' => true, 'error' => null]);
    } catch (Throwable $e) {
        echo json_encode(['ok' => false, 'error' => get_class($e) . ': ' . $e->getMessage()]);
    }
}
