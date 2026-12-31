[CmdletBinding()]
param(
    [string]$Version = ""
)

$ErrorActionPreference = "Stop"
$RepositoryRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$BuildRoot = Join-Path $RepositoryRoot "build\windows"
$AssetDirectory = Join-Path $BuildRoot "assets"
$InstallerDirectory = Join-Path $BuildRoot "installer"

function Invoke-CodeSigning {
    param([Parameter(Mandatory = $true)][string]$FilePath)

    if ([string]::IsNullOrWhiteSpace($env:WINDOWS_SIGNING_CERTIFICATE)) {
        return
    }
    $SignTool = Get-Command signtool.exe -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source -ErrorAction SilentlyContinue
    if (-not $SignTool) {
        $WindowsKits = "${env:ProgramFiles(x86)}\Windows Kits\10\bin"
        $SignTool = Get-ChildItem -Path "$WindowsKits\*\x64\signtool.exe" -ErrorAction SilentlyContinue |
            Sort-Object FullName -Descending |
            Select-Object -First 1 -ExpandProperty FullName
    }
    if (-not $SignTool) {
        throw "signtool.exe was not found, but WINDOWS_SIGNING_CERTIFICATE is configured."
    }

    $SigningArguments = @(
        "sign", "/fd", "SHA256", "/td", "SHA256",
        "/tr", "http://timestamp.digicert.com",
        "/f", $env:WINDOWS_SIGNING_CERTIFICATE
    )
    if (-not [string]::IsNullOrWhiteSpace($env:WINDOWS_SIGNING_PASSWORD)) {
        $SigningArguments += @("/p", $env:WINDOWS_SIGNING_PASSWORD)
    }
    $SigningArguments += $FilePath
    & $SignTool @SigningArguments
    if ($LASTEXITCODE -ne 0) { throw "Code signing failed for $FilePath." }
}

Push-Location $RepositoryRoot
try {
    if ([string]::IsNullOrWhiteSpace($Version)) {
        $Version = (& python -c "import wifi_agent; print(wifi_agent.APP_VERSION)").Trim()
    }

    if (Test-Path $BuildRoot) {
        Remove-Item -Recurse -Force $BuildRoot
    }
    New-Item -ItemType Directory -Force -Path $AssetDirectory, $InstallerDirectory | Out-Null

    & python "packaging\generate_assets.py" --version $Version --output-dir $AssetDirectory
    if ($LASTEXITCODE -ne 0) { throw "Could not generate installer assets." }

    $ExcludedModules = @(
        "unittest", "pydoc", "doctest", "pdb", "bdb", "difflib",
        "sqlite3", "xmlrpc", "turtle", "turtledemo", "lib2to3",
        "ensurepip", "venv", "idlelib", "curses", "multiprocessing",
        "asyncio", "ftplib", "imaplib", "poplib", "smtplib", "nntplib",
        "telnetlib", "cgi", "cgitb", "mailbox", "tarfile", "decimal",
        "fractions", "statistics", "cProfile", "profile", "pstats",
        "timeit", "trace", "test", "tkinter.test", "tkinter.tix",
        "setuptools", "pkg_resources", "pip", "wheel", "distutils",
        "keyring.backends.SecretService", "keyring.backends.kwallet",
        "keyring.backends.macOS", "keyring.backends.chainer",
        "keyring.backends.libsecret",
        "PIL.ImageTk", "PIL.ImageQt", "PIL.ImageShow", "PIL.ImageEnhance",
        "PIL.ImageFilter", "PIL.ImageChops", "PIL.ImageCms",
        "PIL.WebPImagePlugin", "PIL.TiffImagePlugin", "PIL.PdfImagePlugin",
        "PIL.EpsImagePlugin", "PIL.JpegImagePlugin", "PIL.Jpeg2KImagePlugin",
        "PIL.PsdImagePlugin", "PIL.AvifImagePlugin", "PIL.GifImagePlugin",
        "PIL.IcnsImagePlugin", "PIL.ImImagePlugin", "PIL.PcxImagePlugin",
        "PIL.SgiImagePlugin", "PIL.TgaImagePlugin", "PIL.XbmImagePlugin",
        "PIL.XpmImagePlugin", "PIL.FpxImagePlugin", "PIL.GbrImagePlugin",
        "PIL.MpegImagePlugin", "PIL.MspImagePlugin", "PIL.PalmImagePlugin",
        "PIL.PcdImagePlugin", "PIL.PixarImagePlugin", "PIL.SunImagePlugin",
        "PIL.WalImagePlugin", "PIL.WmfImagePlugin", "PIL.FliImagePlugin",
        "PIL.MicImagePlugin", "PIL.IptcImagePlugin", "PIL.BufrStubImagePlugin",
        "PIL.FitsImagePlugin", "PIL.GribStubImagePlugin", "PIL.Hdf5StubImagePlugin",
        "PIL.McIdasImagePlugin", "PIL.QoiImagePlugin", "PIL.SpiderImagePlugin",
        "PIL.BlpImagePlugin", "PIL.DdsImagePlugin", "PIL.DcxImagePlugin",
        "PIL.FtexImagePlugin", "PIL.MpoImagePlugin"
    )

    $PyInstallerArguments = @(
        "--noconfirm",
        "--clean",
        "--windowed",
        "--onedir",
        "--name", "AutoConnect",
        "--icon", (Join-Path $AssetDirectory "autoconnect.ico"),
        "--version-file", (Join-Path $AssetDirectory "windows-version-info.txt"),
        "--paths", $RepositoryRoot,
        "--paths", $AssetDirectory,
        "--collect-submodules", "autoconnect",
        "--hidden-import", "keyring.backends.Windows",
        "--hidden-import", "win32ctypes.pywin32.win32cred",
        "--hidden-import", "pystray._win32",
        "--distpath", (Join-Path $BuildRoot "dist"),
        "--workpath", (Join-Path $BuildRoot "work"),
        "--specpath", (Join-Path $BuildRoot "spec")
    )
    foreach ($Mod in $ExcludedModules) {
        $PyInstallerArguments += @("--exclude-module", $Mod)
    }
    $WindowsIcon = Join-Path $RepositoryRoot "assets\icons\autoconnect.ico"
    if (Test-Path $WindowsIcon) {
        $PyInstallerArguments += @("--add-data", "$WindowsIcon;assets\icons")
    }
    $PyInstallerArguments += "wifi_agent.py"
    & python -m PyInstaller @PyInstallerArguments
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed." }

    # Prune unused Tcl/Tk demos, timezone data, tix, and non-English message catalogs.
    $DistDir = Join-Path $BuildRoot "dist\AutoConnect"
    foreach ($Pattern in @("tzdata", "demos", "tix*", "msgs")) {
        Get-ChildItem -Path $DistDir -Recurse -Directory -Filter $Pattern -ErrorAction SilentlyContinue |
            Where-Object { $_.FullName -match "tcl|tk" } |
            Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
    }
    $UncompressedMB = [math]::Round(((Get-ChildItem -Path $DistDir -Recurse -File | Measure-Object -Property Length -Sum).Sum) / 1MB, 2)
    Write-Host "Uncompressed Windows app bundle size: $UncompressedMB MB"

    $ApplicationExecutable = Join-Path $DistDir "AutoConnect.exe"
    & $ApplicationExecutable self-test
    if ($LASTEXITCODE -ne 0) { throw "The packaged Windows application failed its startup self-test." }
    Invoke-CodeSigning $ApplicationExecutable

    $CompilerCandidates = @(
        (Get-Command ISCC.exe -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source -ErrorAction SilentlyContinue),
        "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
        "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
        "$env:ProgramFiles\Inno Setup 7\ISCC.exe"
    ) | Where-Object { $_ -and (Test-Path $_) }
    $Compiler = $CompilerCandidates | Select-Object -First 1
    if (-not $Compiler) {
        throw "Inno Setup 6 or 7 was not found. Install it and rerun this script."
    }

    & $Compiler "/DAppVersion=$Version" "/DBuildRoot=$BuildRoot" "/DOutputDir=$InstallerDirectory" "packaging\windows\WiFiAgent.iss"
    if ($LASTEXITCODE -ne 0) { throw "Inno Setup compilation failed." }
    $Installers = @(Get-ChildItem -Path $InstallerDirectory -Filter "*.exe")
    if ($Installers.Count -ne 1) { throw "Expected exactly one Windows installer, found $($Installers.Count)." }
    Invoke-CodeSigning $Installers[0].FullName

    Write-Host "Windows installer created in $InstallerDirectory"
}
finally {
    Pop-Location
}
