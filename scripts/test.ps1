$ErrorActionPreference = "Stop"

function Find-Python {
    $candidates = @("python", "py")
    $userPython = Join-Path $env:LOCALAPPDATA "Programs\Python"
    if (Test-Path $userPython) {
        $candidates += Get-ChildItem $userPython -Filter python.exe -Recurse -ErrorAction SilentlyContinue |
            Select-Object -ExpandProperty FullName
    }
    foreach ($candidate in $candidates) {
        if ($candidate -like "*.exe" -or (Get-Command $candidate -ErrorAction SilentlyContinue)) {
            try {
                & $candidate -c "import ast" 2>$null
                if ($LASTEXITCODE -eq 0) {
                    return $candidate
                }
            } catch {
                # Try the next launcher; a broken embedded Python is common on Windows.
            }
        }
    }
    throw "A working Python interpreter was not found. Install Python 3.10+ and make python or py available on PATH."
}

$python = Find-Python
& $python scripts/check.py
& $python -m pytest -q @args
if ($LASTEXITCODE -ne 0) {
    throw "Tests failed or pytest is not installed. Install project requirements first: python -m pip install -r requirements.txt"
}
