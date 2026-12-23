$ErrorActionPreference = 'Stop'

$ContainerName = if ($env:POSTGRES_CONTAINER_NAME) { $env:POSTGRES_CONTAINER_NAME } else { 'memory-rag-postgres' }
$PostgresImage = if ($env:POSTGRES_IMAGE) { $env:POSTGRES_IMAGE } else { 'pgvector/pgvector:pg16' }
$PostgresDb = if ($env:POSTGRES_DB) { $env:POSTGRES_DB } else { 'memory_rag' }
$PostgresUser = if ($env:POSTGRES_USER) { $env:POSTGRES_USER } else { 'memory_rag' }
$PostgresPassword = if ($env:POSTGRES_PASSWORD) { $env:POSTGRES_PASSWORD } else { 'memory_rag_dev' }
$PostgresPort = if ($env:POSTGRES_PORT) { $env:POSTGRES_PORT } else { '5432' }

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    throw 'Docker is required. Install/start Docker Desktop or Docker Engine and try again.'
}

$ExistingContainer = docker ps --all --filter "name=^/${ContainerName}$" --format '{{.Names}}'
if ($LASTEXITCODE -ne 0) { throw 'Could not query Docker containers.' }

if ($ExistingContainer -contains $ContainerName) {
    $Running = docker container inspect --format '{{.State.Running}}' $ContainerName
    if ($Running.Trim() -ne 'true') {
        docker start $ContainerName
        if ($LASTEXITCODE -ne 0) { throw "Could not start container '$ContainerName'." }
    } else {
        Write-Output "Container '$ContainerName' is already running."
    }
} else {
    docker run --detach `
        --name $ContainerName `
        --publish "${PostgresPort}:5432" `
        --env "POSTGRES_DB=$PostgresDb" `
        --env "POSTGRES_USER=$PostgresUser" `
        --env "POSTGRES_PASSWORD=$PostgresPassword" `
        --volume "${ContainerName}-data:/var/lib/postgresql/data" `
        --volume "$(Join-Path $PSScriptRoot 'init'):/docker-entrypoint-initdb.d:ro" `
        $PostgresImage
    if ($LASTEXITCODE -ne 0) { throw "Could not create container '$ContainerName'." }
}

Write-Output "PostgreSQL connection: postgresql://${PostgresUser}:<password>@localhost:${PostgresPort}/${PostgresDb}"
Write-Output 'pgvector is enabled on first initialization by bin/init/01-enable-vector.sql.'
