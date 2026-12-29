#!/usr/bin/env pwsh
<#
.SYNOPSIS
    Installe uv, HarnessLab, le modele Qwen par defaut, les composants facultatifs et le
    modele temoin de l'atelier LLM sans droits administrateur, puis lance l'application.
    Un composant facultatif en echec n'empeche ni les autres ni le lancement. Idempotent :
    relancer ce script ne retelecharge rien de deja present et met les composants a jour.

.PARAMETER InstallDir
    Dossier du projet. Par defaut : le dossier du script s'il contient deja
    pyproject.toml (clone ou zip existant), sinon "<Documents>\HarnessLab".

.PARAMETER DataDir
    Dossier de donnees (venv, caches, modeles). Par defaut HARNESS_LAB_DATA_DIR ou
    "%LOCALAPPDATA%\HarnessLab". Reste toujours hors de $InstallDir et de Documents.

.PARAMETER UvInstallDir
    Dossier d'installation de uv (passe a son installeur via UV_INSTALL_DIR).

.PARAMETER NoLaunch
    Installe tout, mais n'ouvre pas l'application a la fin.

.PARAMETER Minimal
    Version legere : la base et Qwen seulement, sans composant facultatif ni modele temoin.
    Equivalent : HARNESS_LAB_MINIMAL=1 (sous `irm | iex`, qui ne passe pas d'option). Ne retire
    rien d'une installation complete deja en place.

.PARAMETER Models
    Modeles locaux facultatifs a telecharger en plus de Qwen3.5-2B (qui reste le modele par
    defaut), identifiants separes par des virgules : qwen3.5-0.8b, minicpm5, granite-4.0-350m, granite-4.0-1b. `-Models list`
    affiche la table (identifiant, fichier, taille, licence) puis s'arrete. Equivalent :
    HARNESS_LAB_MODELS=id1,id2 (sous `irm | iex`, qui ne passe pas d'option). Chaque fichier
    est verifie par son empreinte SHA-256 apres telechargement.

.PARAMETER WithMiniCPM
    Alias de `-Models minicpm5` (publie en 1.2.0). Equivalent : HARNESS_LAB_WITH_MINICPM=1.

.PARAMETER DryRun
    Affiche les dossiers resolus sans rien installer, cloner, telecharger ni lancer.
#>
[CmdletBinding()]
param(
    [string]$InstallDir,
    [string]$DataDir,
    [string]$UvInstallDir,
    [switch]$NoLaunch,
    [switch]$Minimal,
    [string[]]$Models,
    [switch]$WithMiniCPM,
    [switch]$DryRun
)

# Corps dans un bloc enfant : sous `irm | iex`, ses variables et preferences ne restent
# pas dans la session de l'utilisateur.
& {
    $ErrorActionPreference = 'Stop'

    # 2.0.0 : une variable HARNESS_LAB_X absente est lue sous son ancien nom WAVESTACK_X, avec
    # un avertissement (sans rien ecrire dans la session de l'utilisateur).
    function Get-EnvCompat([string]$Name) {
        $value = [Environment]::GetEnvironmentVariable("HARNESS_LAB_$Name")
        if ($null -ne $value) { return $value }
        $value = [Environment]::GetEnvironmentVariable("WAVESTACK_$Name")
        if ($null -ne $value) {
            Write-Warning "WAVESTACK_$Name est obsolete, utilisez HARNESS_LAB_$Name (lue en repli)."
        }
        return $value
    }

    # Memes valeurs que README.md (une seule source de verite : voir tests/test_installers.py)
    $QwenUrl  = 'https://huggingface.co/unsloth/Qwen3.5-2B-GGUF/resolve/f6d5376be1edb4d416d56da11e5397a961aca8ae/Qwen3.5-2B-Q4_K_M.gguf'
    $QwenFile = 'Qwen3.5-2B-Q4_K_M.gguf'
    # Revision epinglee (1 280 835 840 octets) ; empreinte verifiee avant le nom definitif.
    $QwenSha256 = 'aaf42c8b7c3cab2bf3d69c355048d4a0ee9973d48f16c731c0520ee914699223'
    # Modeles locaux facultatifs : une seule table, lue par -Models (revision epinglee, taille,
    # licence et empreinte SHA-256 verifiee apres telechargement).
    $OptionalModels = @(
        @{ Id = 'qwen3.5-0.8b'; Size = '0,5 Go'; Bytes = 532517120; License = 'Apache-2.0'
           File = 'Qwen3.5-0.8B-Q4_K_M.gguf'
           Sha256 = 'bd258782e35f7f458f8aced1adc053e6e92e89bc735ba3be89d38a06121dc517'
           Url = 'https://huggingface.co/unsloth/Qwen3.5-0.8B-GGUF/resolve/6ab461498e2023f6e3c1baea90a8f0fe38ab64d0/Qwen3.5-0.8B-Q4_K_M.gguf' },
        @{ Id = 'minicpm5'; Size = '1,5 Go'; Bytes = 1561318368; License = 'Apache-2.0'
           File = 'MiniCPM5-2B-Q4_K_M.gguf'
           Sha256 = 'ec2d5801640099e97d8d7e8003ad4d81f336e757811f03a26173dddf386602fd'
           Url = 'https://huggingface.co/openbmb/MiniCPM5-2B-GGUF/resolve/2079a22f3beaa4e306449978533478fe0522f4b3/MiniCPM5-2B-Q4_K_M.gguf' },
        @{ Id = 'granite-4.0-350m'; Size = '0,2 Go'; Bytes = 236985760; License = 'Apache-2.0'
           File = 'granite-4.0-350m-Q4_K_M.gguf'
           Sha256 = '771c588a49607f274a2bba3185733607ebe6f74b996ab90e2d6bee0d98bcec52'
           Url = 'https://huggingface.co/ibm-granite/granite-4.0-350m-GGUF/resolve/b8208a86a58427e1739265318028eb5895b74bf2/granite-4.0-350m-Q4_K_M.gguf' },
        @{ Id = 'granite-4.0-1b'; Size = '1,0 Go'; Bytes = 1023645440; License = 'Apache-2.0'
           File = 'granite-4.0-1b-Q4_K_M.gguf'
           Sha256 = '22ec0f9cc99a90185312de3c882c84e7bd6789bdd050389844380a01a831d7f1'
           Url = 'https://huggingface.co/ibm-granite/granite-4.0-1b-GGUF/resolve/b27c2fe3f211b7f44e80fa620177aea371099aaa/granite-4.0-1b-Q4_K_M.gguf' }
    )
    # Composants facultatifs : les extras de pyproject.toml, dans le meme ordre.
    $Extras = @(
        @{ Id = 'compression'; Label = 'Compression' },
        @{ Id = 'guardrails'; Label = 'Garde-fous' },
        @{ Id = 'rag-alt'; Label = 'FAISS et LanceDB' },
        @{ Id = 'greenops'; Label = 'GreenOps' },
        @{ Id = 'decision'; Label = 'Classifieur local de System One' },
        @{ Id = 'otel'; Label = 'Export OpenTelemetry' }
    )
    # Modele temoin de l'atelier LLM : memes valeurs que [llm_lab.witness] de harness-lab.toml.
    $Witness = @{
        File = 'granite-4.0-350m-Q8_0.gguf'; Bytes = 378138016
        Sha256 = '9595dafb4ed15aa02512c8ea26188744192a6f09530eae0a2747bd3ada96cd36'
        Url = 'https://huggingface.co/ibm-granite/granite-4.0-350m-GGUF/resolve/b8208a86a58427e1739265318028eb5895b74bf2/granite-4.0-350m-Q8_0.gguf'
    }
    # Place a prevoir, en Mo : environnement Python de base, composants facultatifs, Qwen.
    $BaseMB = 500
    $ExtrasMB = 1400
    $QwenMB = 1300
    $RepoUrl  = 'https://github.com/Aliquanto3/harness-lab.git'
    $ZipUrl   = 'https://github.com/Aliquanto3/harness-lab/archive/refs/heads/main.zip'
    $ZipRoot  = 'harness-lab-main'

    # -- Modeles facultatifs demandes : valides avant toute action (rien n'est cree si un
    #    identifiant est inconnu). `list` affiche la table et s'arrete.
    $requested = @()
    # [string[]] : `-Models a,b` saisi dans une session PowerShell arrive en tableau, sous -File en
    # une chaine ; les deux formes sont rejointes puis coupees aux virgules.
    $modelsArg = if ($Models) { $Models -join ',' } else { (Get-EnvCompat 'MODELS') }
    if ($modelsArg) {
        $requested += @($modelsArg -split ',' | ForEach-Object { $_.Trim().ToLowerInvariant() } | Where-Object { $_ })
    }
    if ($WithMiniCPM -or ((Get-EnvCompat 'WITH_MINICPM') -eq '1')) { $requested += 'minicpm5' }
    if ($requested -contains 'list') {
        Write-Host 'Modeles facultatifs (Qwen3.5-2B est toujours telecharge) :'
        foreach ($m in $OptionalModels) {
            Write-Host ('  {0,-14} {1,-28} {2,-8} {3}' -f $m.Id, $m.File, $m.Size, $m.License)
        }
        return
    }
    $validIds = @($OptionalModels | ForEach-Object { $_.Id })
    foreach ($id in $requested) {
        if ($validIds -notcontains $id) {
            throw "Modele facultatif inconnu : '$id'. Identifiants valides : $($validIds -join ', ')."
        }
    }
    $selected = @($OptionalModels | Where-Object { $requested -contains $_.Id })

    # Verifie l'empreinte SHA-256 d'un fichier telecharge ; non conforme : fichier supprime et arret.
    # SHA256 de .NET plutot que Get-FileHash : Windows PowerShell 5.1 lance depuis PowerShell 7
    # (install.bat dans un terminal pwsh) herite de son PSModulePath et ne trouve plus Get-FileHash.
    function Test-ModelHash([string]$Path, [string]$Expected) {
        $stream = [IO.File]::OpenRead($Path)
        try {
            $sha = [Security.Cryptography.SHA256]::Create()
            $actual = -join ($sha.ComputeHash($stream) | ForEach-Object { $_.ToString('x2') })
        } finally {
            $stream.Dispose()
        }
        if ($actual -ne $Expected.ToLowerInvariant()) {
            [IO.File]::Delete($Path)
            throw "Empreinte SHA-256 non conforme pour $(Split-Path -Leaf $Path) : fichier supprime. Attendue $Expected, obtenue $actual."
        }
    }

    # Lance un programme, dont $LASTEXITCODE dit seul s'il a echoue : sortie redirigee vers un fichier
    # (`*> journal.txt`), Windows PowerShell 5.1 fait sinon une erreur bloquante de sa sortie stderr,
    # ou uv et git ecrivent leur progression.
    function Invoke-Native([string]$Program) {
        $ErrorActionPreference = 'Continue'
        & $Program @args
    }

    # Place libre, en Mo, sur le disque d'un dossier (qui peut ne pas exister) ; $null si elle est
    # illisible (partage reseau) : l'installation continue alors sans cette verification.
    function Get-FreeMB([string]$Path) {
        try {
            $root = [IO.Path]::GetPathRoot([IO.Path]::GetFullPath($Path))
            return [math]::Floor(([IO.DriveInfo]$root).AvailableFreeSpace / 1MB)
        } catch {
            return $null
        }
    }

    # -- Dossier du projet : sur place si on est deja dans un clone ou un zip, sinon un
    #    dossier visible sous Documents (chemin reel, eventuellement redirige par OneDrive).
    if (-not $InstallDir) {
        if ($PSScriptRoot -and (Test-Path (Join-Path $PSScriptRoot 'pyproject.toml'))) {
            $InstallDir = $PSScriptRoot
        } else {
            $documents = [Environment]::GetFolderPath('MyDocuments')
            $InstallDir = Join-Path $documents 'HarnessLab'
        }
    }

    # -- Dossier de donnees : venv, caches et modeles, jamais sous Documents/OneDrive.
    if (-not $DataDir) {
        $DataDir = (Get-EnvCompat 'DATA_DIR')
        $DefaultDataDir = -not $DataDir
        if ($DefaultDataDir) { $DataDir = Join-Path $env:LOCALAPPDATA 'HarnessLab' }
        # 2.0.0 : l'ancien dossier par defaut est copie une fois (jamais supprime), vers le
        # nouveau dossier par defaut seulement, comme l'application (`compat`).
        $LegacyDataDir = Join-Path $env:LOCALAPPDATA 'WaveStack'
        if ($DefaultDataDir -and -not $DryRun -and -not (Test-Path -LiteralPath $DataDir) -and (Test-Path -LiteralPath $LegacyDataDir -PathType Container)) {
            Write-Host "Copie de l'ancien dossier de donnees $LegacyDataDir vers $DataDir (l'ancien reste en place)..."
            $staging = "$DataDir.migration"
            if (Test-Path -LiteralPath $staging) { Remove-Item -LiteralPath $staging -Recurse -Force }
            Copy-Item -LiteralPath $LegacyDataDir -Destination $staging -Recurse
            Move-Item -LiteralPath $staging -Destination $DataDir
        }
    }
    $VenvDir   = Join-Path $DataDir 'venv'
    $CacheDir  = Join-Path $DataDir 'uv-cache'
    $ModelsDir = Join-Path $DataDir 'models'
    $ModelPath = Join-Path $ModelsDir $QwenFile
    $WitnessPath = Join-Path $ModelsDir $Witness.File
    $Full = -not ($Minimal -or ($env:HARNESS_LAB_MINIMAL -eq '1'))

    Write-Host "Projet      : $InstallDir"
    Write-Host "Donnees     : $DataDir"
    Write-Host "Modele Qwen : $ModelPath"
    foreach ($m in $selected) { Write-Host "Modele $($m.Id) : $(Join-Path $ModelsDir $m.File)" }
    if ($Full) {
        Write-Host "Modele temoin : $WitnessPath"
        Write-Host "Composants  : $(($Extras | ForEach-Object { $_.Label }) -join ', ')"
    } else {
        Write-Host 'Composants  : aucun (version legere)'
    }

    if ($DryRun) {
        Write-Host "(mode a blanc : aucune commande reseau ou d'installation executee)"
        return
    }

    # -- uv, dans le profil utilisateur, sans droits administrateur.
    if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
        Write-Host 'Installation de uv...'
        if ($UvInstallDir) { $env:UV_INSTALL_DIR = $UvInstallDir }
        Invoke-Native powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
        if ($LASTEXITCODE -ne 0) { throw "L'installation de uv a echoue (code $LASTEXITCODE)." }
        $uvBin = if ($UvInstallDir) { $UvInstallDir } else { Join-Path $env:USERPROFILE '.local\bin' }
        $env:PATH = "$uvBin;$env:PATH"
    }

    # -- Projet : clone si absent ; inchange s'il est deja la (idempotent).
    if (-not (Test-Path (Join-Path $InstallDir 'pyproject.toml'))) {
        Write-Host "Recuperation de HarnessLab dans $InstallDir..."
        $parent = Split-Path -Parent $InstallDir
        if ($parent) { New-Item -ItemType Directory -Force -Path $parent | Out-Null }
        if (Get-Command git -ErrorAction SilentlyContinue) {
            Invoke-Native git clone $RepoUrl $InstallDir
            if ($LASTEXITCODE -ne 0) { throw "git clone a echoue (code $LASTEXITCODE)." }
        } else {
            # Pas de git sur le poste : archive zip de la branche main, sans droits admin.
            $zip = Join-Path $env:TEMP 'harness-lab-main.zip'
            Invoke-WebRequest -UseBasicParsing $ZipUrl -OutFile $zip
            Expand-Archive -LiteralPath $zip -DestinationPath $parent -Force
            Rename-Item -LiteralPath (Join-Path $parent $ZipRoot) (Split-Path -Leaf $InstallDir)
            [IO.File]::Delete($zip)  # Remove-Item refuse les chemins courts 8.3 de %TEMP%
        }
    } else {
        Write-Host "HarnessLab deja present dans $InstallDir, pas de nouveau clone."
    }

    # -- Installation et lancement avec le meme environnement : venv et caches sous le dossier de
    #    donnees, jamais sous Documents ; l'appli lit ses modeles dans le meme dossier. Variables
    #    retirees ensuite (session de `irm | iex`).
    $saved = @{}
    $vars = @{ UV_PROJECT_ENVIRONMENT = $VenvDir; UV_CACHE_DIR = $CacheDir; HARNESS_LAB_DATA_DIR = $DataDir }
    foreach ($k in $vars.Keys) { $saved[$k] = [Environment]::GetEnvironmentVariable($k); Set-Item "env:$k" $vars[$k] }
    Push-Location $InstallDir
    try {
        # -- Place libre, verifiee avant tout telechargement ; ce qui est deja present ne compte pas.
        $needMB = 0
        if (-not (Test-Path (Join-Path $VenvDir 'pyvenv.cfg'))) { $needMB += $BaseMB }
        if (-not (Test-Path $ModelPath)) { $needMB += $QwenMB }
        foreach ($m in $selected) {
            if (-not (Test-Path (Join-Path $ModelsDir $m.File))) { $needMB += [math]::Ceiling($m.Bytes / 1MB) }
        }
        $withWitness = $Full
        $withExtras = $Full
        $tightExtras = $false
        $missing = @()
        $freeMB = Get-FreeMB $DataDir
        if ($null -eq $freeMB) {
            Write-Warning "Place libre illisible pour $DataDir : verification ignoree."
        } else {
            if ($freeMB -lt $needMB) {
                throw "Espace disque insuffisant pour $DataDir : $needMB Mo necessaires, $freeMB Mo libres. Liberez de la place ou choisissez un autre dossier avec -DataDir."
            }
            if ($Full) {
                if (-not (Test-Path $WitnessPath)) {
                    $witnessMB = [math]::Ceiling($Witness.Bytes / 1MB)
                    if ($freeMB -lt $needMB + $witnessMB) {
                        $withWitness = $false
                        $missing += 'Modele temoin'
                    } else {
                        $needMB += $witnessMB
                    }
                }
                $tightExtras = $freeMB -lt $needMB + $ExtrasMB
            }
        }

        # -- Base : son echec arrete l'installation.
        Write-Host 'Installation de la base...'
        Invoke-Native uv sync --locked --inexact
        if ($LASTEXITCODE -ne 0) { throw "L'installation de la base a echoue (uv sync, code $LASTEXITCODE)." }

        # -- Place trop juste pour les composants : certains sont peut-etre deja installes, uv le dit
        #    sans rien telecharger (apres la base, qu'une mise a jour de HarnessLab change aussi).
        if ($tightExtras) {
            foreach ($extra in $Extras) {
                Invoke-Native uv sync --locked --extra $extra.Id --inexact --check -qq
                if ($LASTEXITCODE -ne 0) { $withExtras = $false; $missing += $extra.Label }
            }
        }
        if ($missing) {
            Write-Warning "Espace disque insuffisant pour l'installation complete ($freeMB Mo libres). Non installe ou non mis a jour : $($missing -join ', ')."
        }

        # -- Modele Qwen : telecharge si absent (idempotent).
        New-Item -ItemType Directory -Force -Path $ModelsDir | Out-Null
        if (-not (Test-Path $ModelPath)) {
            Write-Host 'Telechargement du modele Qwen (1,3 Go)...'
            $ProgressPreference = 'SilentlyContinue'
            # Telechargement vers .part puis renommage : une coupure ne laisse pas un faux modele.
            Invoke-WebRequest -UseBasicParsing $QwenUrl -OutFile "$ModelPath.part"
            # PowerShell 5.1 garde sans erreur un fichier coupe : seule l'empreinte le voit.
            Test-ModelHash "$ModelPath.part" $QwenSha256
            Move-Item -Force -LiteralPath "$ModelPath.part" $ModelPath
        } else {
            Write-Host 'Modele Qwen deja present, pas de nouveau telechargement.'
        }

        # -- Modeles facultatifs (-Models) : telecharges si absents, verifies par empreinte.
        foreach ($m in $selected) {
            $path = Join-Path $ModelsDir $m.File
            if (-not (Test-Path $path)) {
                Write-Host "Telechargement du modele $($m.Id) ($($m.Size))..."
                $ProgressPreference = 'SilentlyContinue'
                Invoke-WebRequest -UseBasicParsing $m.Url -OutFile "$path.part"
                Test-ModelHash "$path.part" $m.Sha256
                Move-Item -Force -LiteralPath "$path.part" $path
            } else {
                Write-Host "Modele $($m.Id) deja present, pas de nouveau telechargement."
            }
        }

        # -- Composants facultatifs : tous d'un coup ; en cas d'echec, un essai par composant, en
        #    cumulant ceux deja reussis. --inexact : rien de deja installe n'est retire.
        if ($withExtras) {
            Write-Host "Installation des composants facultatifs (environ 1,3 Go la premiere fois)..."
            Invoke-Native uv sync --locked --all-extras --inexact
            if ($LASTEXITCODE -ne 0) {
                Write-Host 'Installation groupee impossible : essai composant par composant...'
                $done = @()
                foreach ($extra in $Extras) {
                    Write-Host "Composant : $($extra.Label)..."
                    $try = $done + @('--extra', $extra.Id)
                    Invoke-Native uv sync --locked @try --inexact
                    if ($LASTEXITCODE -eq 0) { $done = $try } else { $missing += $extra.Label }
                }
            }
        }

        # -- Modele temoin de l'atelier LLM : facultatif, verifie par empreinte.
        if ($withWitness) {
            if (-not (Test-Path $WitnessPath)) {
                Write-Host 'Telechargement du modele temoin (378 Mo)...'
                try {
                    $ProgressPreference = 'SilentlyContinue'
                    Invoke-WebRequest -UseBasicParsing $Witness.Url -OutFile "$WitnessPath.part"
                    Test-ModelHash "$WitnessPath.part" $Witness.Sha256
                    Move-Item -Force -LiteralPath "$WitnessPath.part" $WitnessPath
                } catch {
                    Write-Warning "Modele temoin non installe : $($_.Exception.Message)"
                    [IO.File]::Delete("$WitnessPath.part")
                    $missing += 'Modele temoin'
                }
            } else {
                Write-Host 'Modele temoin deja present, pas de nouveau telechargement.'
            }
        }

        # -- Bilan, avant le lancement (qui occupe le terminal jusqu'a la fermeture).
        Write-Host ''
        if ($missing) {
            Write-Host "Installation terminee. Il manque : $($missing -join ', ')."
            Write-Host "HarnessLab fonctionne sans, et l'application proposera de l'installer. Vous pouvez aussi relancer ce script (avec -Minimal pour ne plus essayer)."
        } elseif ($Full) {
            Write-Host 'Installation complete terminee.'
        } else {
            Write-Host 'Installation legere terminee (base et modele Qwen).'
        }

        if (-not $NoLaunch) {
            Write-Host 'Lancement de HarnessLab...'
            Invoke-Native uv run harness-lab
        }
    } finally {
        Pop-Location
        foreach ($k in $saved.Keys) { [Environment]::SetEnvironmentVariable($k, $saved[$k]) }
    }

    Write-Host ''
    Write-Host 'Pour relancer HarnessLab plus tard : reexecutez install.bat (ou install.ps1) dans ce dossier.'
}
