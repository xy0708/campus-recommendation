Set-Location $PSScriptRoot
if (Test-Path -LiteralPath "$env:USERPROFILE\.claude\settings.json") {
    python run.py --deepseek
} else {
    $modelKey = Read-Host 'DeepSeek API Key' -AsSecureString
    $modelPtr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($modelKey)
    try {
        $env:LLM_BACKEND = 'deepseek'
        $env:LLM_MODEL = 'deepseek-chat'
        $env:LLM_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($modelPtr)
        python run.py
    } finally {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($modelPtr)
        Remove-Item Env:LLM_API_KEY -ErrorAction SilentlyContinue
    }
}
