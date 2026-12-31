param([ValidateRange(1024, 65535)][int]$Port = 11435)

$ErrorActionPreference = 'Stop'
$env:OLLAMA_HOST = "127.0.0.1:$Port"
$env:OLLAMA_NUM_PARALLEL = '1'
# The conversation model uses the GPU; our fine-tuned health model runs on the CPU beside it.
$env:OLLAMA_MAX_LOADED_MODELS = '2'
$env:OLLAMA_CONTEXT_LENGTH = '8192'
# Keep a small margin so that the 4B model fits on a 4 GB GPU instead of spilling to RAM.
$env:LLAMA_ARG_FIT_TARGET = '256'
if (-not (Get-Command ollama -ErrorAction SilentlyContinue)) {
    throw 'Ollama is required. Install it, then run this script again.'
}
& ollama serve
exit $LASTEXITCODE
