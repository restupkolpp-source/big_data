$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$node = 'accidents06-worker2'
if ((docker inspect -f '{{index .Config.Labels "io.x-k8s.kind.cluster"}}' $node) -ne 'accidents06') {
    throw 'Expected the second worker of accidents06'
}
docker pause $node
if ($LASTEXITCODE) {throw 'Could not pause worker'}
try {
    docker compose run --rm --no-deps load-generator python -c "from check import load,metrics; assert load(40,10,'failure') >= .999 and metrics['failure_p99_ms'] < 100"
    if ($LASTEXITCODE) {throw 'Failure SLA missed'}
} finally {
    docker unpause $node
}
