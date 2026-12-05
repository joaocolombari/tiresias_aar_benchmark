$ErrorActionPreference = "Stop"

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    py -3.11 -m venv .venv
}

$Python = Resolve-Path ".venv\Scripts\python.exe"
& $Python -m pip install --upgrade pip
& $Python -m pip install -r requirements-server.txt

# The benchmark imports clarity.evaluator.mbstoi and clarity.evaluator.haspi.
# Installing pyclarity's complete dependency set also pulls pyflac, which
# requires MSVC on Windows but is unrelated to either metric. The server
# requirements install numba separately because HASPI needs it.
& $Python -m pip install --no-deps "pyclarity==0.9.0"
& $Python -c "from clarity.evaluator.mbstoi import mbstoi; print('MBSTOI import OK')"
& $Python -c "from clarity.evaluator.haspi import haspi_v2; print('HASPI import OK')"

Write-Host "Windows benchmark environment is ready."
