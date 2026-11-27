$ErrorActionPreference = 'Stop'
$h = Invoke-RestMethod 'http://127.0.0.1:3210/v1/health'
if ($h.status -ne 'healthy' -or $h.dataset.catalog_products -le 0) { throw 'Dataset health check failed.' }
$p = Invoke-RestMethod 'http://127.0.0.1:3200/api/intent/inspect'
if (!$p.examples.Count) { throw 'The storefront proxy did not return diagnosed training queries.' }
$comparison = Invoke-RestMethod "http://127.0.0.1:3200/api/intent/inspect?example=$($p.examples[0].id)"
if (!$comparison.judged -or !$comparison.arms.lexical_v1 -or !$comparison.arms.hybrid_v2) { throw 'Both rankers did not return a judged diagnostic.' }
"INTENT loopback smoke passed for $($h.dataset.catalog_products) products."
