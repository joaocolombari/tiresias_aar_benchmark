$ErrorActionPreference = "Stop"

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    py -3.11 -m venv .venv
}

$Python = Resolve-Path ".venv\Scripts\python.exe"
& $Python -m pip install --upgrade pip
& $Python -m pip install -r requirements-server.txt

# The benchmark imports only clarity.evaluator.mbstoi. Installing pyclarity's
# complete dependency set also pulls pyflac, which requires MSVC on Windows but
# is unrelated to MBSTOI.
& $Python -m pip install --no-deps "pyclarity==0.9.0"
& $Python -c "from clarity.evaluator.mbstoi import mbstoi; print('MBSTOI import OK')"

Write-Host "Windows benchmark environment is ready."
