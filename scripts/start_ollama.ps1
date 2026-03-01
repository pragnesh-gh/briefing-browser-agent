# start_ollama.ps1
# Run this INSTEAD of clicking the Ollama tray icon when using the browser agent.
# Sets memory-saving env vars before starting the server.
#
# Usage (from PowerShell):
#   .\scripts\start_ollama.ps1
#
# What each variable does:
#   OLLAMA_FLASH_ATTENTION   - flash attention kernel: ~30% KV cache reduction on RTX 30xx (Ampere)
#   OLLAMA_KV_CACHE_TYPE     - quantise KV cache to 8-bit: ~50% VRAM vs default fp16
#   OLLAMA_NUM_PARALLEL      - max concurrent requests: 1 = no duplicate model loading
#   OLLAMA_MAX_LOADED_MODELS - only one model hot in VRAM at a time
#   OLLAMA_CONTEXT_LENGTH    - global default context window (overridden per-request by num_ctx)
#   OLLAMA_KEEP_ALIVE        - how long model stays in VRAM between calls (10m = snappy reruns)

$env:OLLAMA_FLASH_ATTENTION    = "1"
$env:OLLAMA_KV_CACHE_TYPE      = "q8_0"
$env:OLLAMA_NUM_PARALLEL       = "1"
$env:OLLAMA_MAX_LOADED_MODELS  = "1"
$env:OLLAMA_CONTEXT_LENGTH     = "4096"
$env:OLLAMA_KEEP_ALIVE         = "10m"

Write-Host "Ollama env vars set:" -ForegroundColor Cyan
Write-Host "  OLLAMA_FLASH_ATTENTION   = $env:OLLAMA_FLASH_ATTENTION"
Write-Host "  OLLAMA_KV_CACHE_TYPE     = $env:OLLAMA_KV_CACHE_TYPE"
Write-Host "  OLLAMA_NUM_PARALLEL      = $env:OLLAMA_NUM_PARALLEL"
Write-Host "  OLLAMA_MAX_LOADED_MODELS = $env:OLLAMA_MAX_LOADED_MODELS"
Write-Host "  OLLAMA_CONTEXT_LENGTH    = $env:OLLAMA_CONTEXT_LENGTH"
Write-Host "  OLLAMA_KEEP_ALIVE        = $env:OLLAMA_KEEP_ALIVE"
Write-Host ""
Write-Host "Starting Ollama..." -ForegroundColor Green

& "C:\Users\ppk_2\AppData\Local\Programs\Ollama\ollama.exe" serve
