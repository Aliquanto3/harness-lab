#!/usr/bin/env bash
# Installe uv, HarnessLab, le modele Qwen par defaut, les composants facultatifs et le modele
# temoin de l'atelier LLM sans droits administrateur, puis lance l'application. Un composant
# facultatif en echec n'empeche ni les autres ni le lancement. Idempotent : relancer ce script
# ne retelecharge rien de deja present et met les composants a jour.
#
# Option : --minimal (ou HARNESS_LAB_MINIMAL=1), version legere : la base et Qwen seulement, sans
# composant facultatif ni modele temoin. Ne retire rien d'une installation complete deja en place.
#
# Surcharges (dossiers d'installation, utiles aussi pour les tests) :
#   HARNESS_LAB_INSTALL_DIR, HARNESS_LAB_DATA_DIR, HARNESS_LAB_UV_INSTALL_DIR,
#   HARNESS_LAB_NO_LAUNCH=1 (installe sans ouvrir l'application), HARNESS_LAB_DRY_RUN=1 (mode a blanc),
#   HARNESS_LAB_MODELS=id1,id2 (telecharge aussi ces modeles locaux facultatifs, verifies par
#   empreinte SHA-256 ; Qwen reste le modele par defaut ; `list` affiche la table et
#   s'arrete), HARNESS_LAB_WITH_MINICPM=1 (alias de HARNESS_LAB_MODELS=minicpm5, publie en 1.2.0).
set -euo pipefail

# Memes valeurs que README.md (une seule source de verite : voir tests/test_installers.py)
QWEN_URL="https://huggingface.co/unsloth/Qwen3.5-2B-GGUF/resolve/f6d5376be1edb4d416d56da11e5397a961aca8ae/Qwen3.5-2B-Q4_K_M.gguf"
QWEN_FILE="Qwen3.5-2B-Q4_K_M.gguf"
# Revision epinglee (1 280 835 840 octets) ; empreinte verifiee avant le nom definitif.
QWEN_SHA256="aaf42c8b7c3cab2bf3d69c355048d4a0ee9973d48f16c731c0520ee914699223"
# Modeles locaux facultatifs : une seule table, lue par HARNESS_LAB_MODELS. Une ligne par modele :
# identifiant|fichier|taille|licence|sha256|url (revision epinglee).
OPTIONAL_MODELS="qwen3.5-0.8b|Qwen3.5-0.8B-Q4_K_M.gguf|0,5 Go|Apache-2.0|bd258782e35f7f458f8aced1adc053e6e92e89bc735ba3be89d38a06121dc517|https://huggingface.co/unsloth/Qwen3.5-0.8B-GGUF/resolve/6ab461498e2023f6e3c1baea90a8f0fe38ab64d0/Qwen3.5-0.8B-Q4_K_M.gguf
minicpm5|MiniCPM5-2B-Q4_K_M.gguf|1,5 Go|Apache-2.0|ec2d5801640099e97d8d7e8003ad4d81f336e757811f03a26173dddf386602fd|https://huggingface.co/openbmb/MiniCPM5-2B-GGUF/resolve/2079a22f3beaa4e306449978533478fe0522f4b3/MiniCPM5-2B-Q4_K_M.gguf
granite-4.0-350m|granite-4.0-350m-Q4_K_M.gguf|0,2 Go|Apache-2.0|771c588a49607f274a2bba3185733607ebe6f74b996ab90e2d6bee0d98bcec52|https://huggingface.co/ibm-granite/granite-4.0-350m-GGUF/resolve/b8208a86a58427e1739265318028eb5895b74bf2/granite-4.0-350m-Q4_K_M.gguf
granite-4.0-1b|granite-4.0-1b-Q4_K_M.gguf|1,0 Go|Apache-2.0|22ec0f9cc99a90185312de3c882c84e7bd6789bdd050389844380a01a831d7f1|https://huggingface.co/ibm-granite/granite-4.0-1b-GGUF/resolve/b27c2fe3f211b7f44e80fa620177aea371099aaa/granite-4.0-1b-Q4_K_M.gguf"
# Composants facultatifs : les extras de pyproject.toml, dans le meme ordre (extra|nom).
EXTRAS="compression|Compression
guardrails|Garde-fous
rag-alt|FAISS et LanceDB
greenops|GreenOps
decision|Classifieur local de System One
otel|Export OpenTelemetry"
# Modele temoin de l'atelier LLM : memes valeurs que [llm_lab.witness] de harness-lab.toml.
WITNESS_FILE="granite-4.0-350m-Q8_0.gguf"
WITNESS_BYTES=378138016
WITNESS_SHA256="9595dafb4ed15aa02512c8ea26188744192a6f09530eae0a2747bd3ada96cd36"
WITNESS_URL="https://huggingface.co/ibm-granite/granite-4.0-350m-GGUF/resolve/b8208a86a58427e1739265318028eb5895b74bf2/granite-4.0-350m-Q8_0.gguf"
# Place a prevoir, en Mo : environnement Python de base, composants facultatifs, Qwen.
BASE_MB=500
EXTRAS_MB=1400
QWEN_MB=1300
REPO_URL="https://github.com/Aliquanto3/harness-lab.git"
TARBALL_URL="https://github.com/Aliquanto3/harness-lab/archive/refs/heads/main.tar.gz"

# 2.0.0 : les anciennes variables WAVESTACK_* restent lues en repli, avec un avertissement.
for _name in INSTALL_DIR DATA_DIR UV_INSTALL_DIR NO_LAUNCH DRY_RUN WITH_MINICPM MODELS; do
    _new="HARNESS_LAB_$_name"
    _old="WAVESTACK_$_name"
    if [ -z "${!_new+x}" ] && [ -n "${!_old+x}" ]; then
        echo "Attention : $_old est obsolete, utilisez $_new (lue en repli)." >&2
        printf -v "$_new" '%s' "${!_old}"
    fi
done

INSTALL_DIR="${HARNESS_LAB_INSTALL_DIR:-}"
DATA_DIR="${HARNESS_LAB_DATA_DIR:-}"
UV_INSTALL_DIR_OVERRIDE="${HARNESS_LAB_UV_INSTALL_DIR:-}"
NO_LAUNCH="${HARNESS_LAB_NO_LAUNCH:-}"
DRY_RUN="${HARNESS_LAB_DRY_RUN:-}"
WITH_MINICPM="${HARNESS_LAB_WITH_MINICPM:-}"
MODELS_ARG="${HARNESS_LAB_MODELS:-}"
MINIMAL="${HARNESS_LAB_MINIMAL:-}"
for arg in ${1+"$@"}; do
    case "$arg" in
        --minimal) MINIMAL=1 ;;
        *)
            echo "Option inconnue : '$arg'. Seule option : --minimal." >&2
            exit 1
            ;;
    esac
done
FULL=1
if [ "$MINIMAL" = "1" ]; then FULL=""; fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd)"

# Verifie l'empreinte SHA-256 d'un fichier telecharge ; non conforme : fichier supprime et arret.
verify_sha256() {
    local path="$1" expected="$2" actual
    if command -v sha256sum >/dev/null 2>&1; then
        actual="$(sha256sum "$path" | cut -d' ' -f1)"
    else
        actual="$(shasum -a 256 "$path" | cut -d' ' -f1)"
    fi
    if [ "$actual" != "$expected" ]; then
        rm -f "$path"
        echo "Empreinte SHA-256 non conforme pour $(basename "$path") : fichier supprime. Attendue $expected, obtenue $actual." >&2
        exit 1
    fi
}

# Place libre, en Mo, sur le disque d'un dossier (qui peut ne pas exister) ; rien si illisible.
# La colonne qui precede le pourcentage : un nom de volume peut contenir des espaces.
free_mb() {
    local dir="$1"
    while [ ! -d "$dir" ] && [ "$dir" != "$(dirname "$dir")" ]; do dir="$(dirname "$dir")"; done
    df -Pk "$dir" 2>/dev/null | awk 'NR == 2 {
        for (i = 2; i <= NF; i++) if ($i ~ /^[0-9]+%$/) { printf "%d", $(i - 1) / 1024; exit }
    }' || true
}

# Ajoute un nom a la liste de ce qui manque.
MISSING=""
add_missing() { MISSING="${MISSING:+$MISSING, }$1"; }

# -- Modeles facultatifs demandes : valides avant toute action (rien n'est cree si un
#    identifiant est inconnu). `list` affiche la table et s'arrete.
REQUESTED=","
if [ -n "$MODELS_ARG" ]; then
    for id in $(echo "$MODELS_ARG" | tr ',' ' ' | tr 'A-Z' 'a-z'); do
        REQUESTED="$REQUESTED$id,"
    done
fi
if [ "$WITH_MINICPM" = "1" ]; then
    REQUESTED="${REQUESTED}minicpm5,"
fi
VALID_IDS="$(echo "$OPTIONAL_MODELS" | cut -d'|' -f1 | paste -sd, - | sed 's/,/, /g')"
case "$REQUESTED" in
    *,list,*)
        echo "Modeles facultatifs (Qwen3.5-2B est toujours telecharge) :"
        echo "$OPTIONAL_MODELS" | while IFS='|' read -r id file size license _ _; do
            printf '  %-14s %-28s %-8s %s
' "$id" "$file" "$size" "$license"
        done
        exit 0
        ;;
esac
for id in $(echo "$REQUESTED" | tr ',' ' '); do
    if ! echo "$OPTIONAL_MODELS" | cut -d'|' -f1 | grep -Fxq -- "$id"; then
        echo "Modele facultatif inconnu : '$id'. Identifiants valides : $VALID_IDS." >&2
        exit 1
    fi
done
# Lignes de la table retenues, dans l'ordre de la table (sans doublon). Parenthese ouvrante du
# motif : bash 3.2 (macOS) ferme sinon $( ) sur celle qui termine le motif.
SELECTED="$(echo "$OPTIONAL_MODELS" | while IFS= read -r line; do
    case "$REQUESTED" in (*",${line%%|*},"*) echo "$line" ;; esac
done)"

# -- Dossier du projet : sur place si on est deja dans un clone ou un zip, sinon un
#    dossier visible sous Documents.
if [ -z "$INSTALL_DIR" ]; then
    if [ -f "$SCRIPT_DIR/pyproject.toml" ]; then
        INSTALL_DIR="$SCRIPT_DIR"
    else
        INSTALL_DIR="$HOME/Documents/HarnessLab"
    fi
fi

# -- Dossier de donnees : venv, caches et modeles, jamais sous Documents.
if [ -z "$DATA_DIR" ]; then
    DATA_DIR="$HOME/.local/share/harness-lab"
    # 2.0.0 : l'ancien dossier par defaut est copie une fois (jamais supprime).
    LEGACY_DATA_DIR="$HOME/.local/share/wavestack"
    if [ -z "$DRY_RUN" ] && [ ! -e "$DATA_DIR" ] && [ -d "$LEGACY_DATA_DIR" ]; then
        echo "Copie de l'ancien dossier de donnees $LEGACY_DATA_DIR vers $DATA_DIR (l'ancien reste en place)..."
        rm -rf "$DATA_DIR.migration"
        mkdir -p "$(dirname "$DATA_DIR")"
        cp -a "$LEGACY_DATA_DIR" "$DATA_DIR.migration"
        mv "$DATA_DIR.migration" "$DATA_DIR"
    fi
fi
VENV_DIR="$DATA_DIR/venv"
CACHE_DIR="$DATA_DIR/uv-cache"
MODELS_DIR="$DATA_DIR/models"
MODEL_PATH="$MODELS_DIR/$QWEN_FILE"
WITNESS_PATH="$MODELS_DIR/$WITNESS_FILE"
EXTRA_LABELS="$(echo "$EXTRAS" | cut -d'|' -f2 | paste -sd, - | sed 's/,/, /g')"

echo "Projet      : $INSTALL_DIR"
echo "Donnees     : $DATA_DIR"
echo "Modele Qwen : $MODEL_PATH"
if [ -n "$SELECTED" ]; then
    echo "$SELECTED" | while IFS='|' read -r id file _; do
        echo "Modele $id : $MODELS_DIR/$file"
    done
fi

if [ -n "$FULL" ]; then
    echo "Modele temoin : $WITNESS_PATH"
    echo "Composants  : $EXTRA_LABELS"
else
    echo "Composants  : aucun (version legere)"
fi

if [ -n "$DRY_RUN" ]; then
    echo "(mode a blanc : aucune commande reseau ou d'installation executee)"
    exit 0
fi

# -- uv, dans le profil utilisateur, sans droits administrateur.
if ! command -v uv >/dev/null 2>&1; then
    echo "Installation de uv..."
    if [ -n "$UV_INSTALL_DIR_OVERRIDE" ]; then
        export UV_INSTALL_DIR="$UV_INSTALL_DIR_OVERRIDE"
    fi
    curl -LsSf https://astral.sh/uv/install.sh | sh
    export PATH="${UV_INSTALL_DIR_OVERRIDE:-$HOME/.local/bin}:$PATH"
fi

# -- Projet : clone si absent ; inchange s'il est deja la (idempotent).
if [ ! -f "$INSTALL_DIR/pyproject.toml" ]; then
    echo "Recuperation de HarnessLab dans $INSTALL_DIR..."
    mkdir -p "$(dirname "$INSTALL_DIR")"
    if command -v git >/dev/null 2>&1; then
        git clone "$REPO_URL" "$INSTALL_DIR"
    else
        # Pas de git sur le poste : archive de la branche main.
        mkdir -p "$INSTALL_DIR"
        curl -fL "$TARBALL_URL" | tar -xz --strip-components=1 -C "$INSTALL_DIR"
    fi
else
    echo "HarnessLab deja present dans $INSTALL_DIR, pas de nouveau clone."
fi

# -- Installation et lancement avec le meme environnement : venv et caches sous le dossier de
#    donnees, jamais sous Documents ; l'appli lit ses modeles dans le meme dossier.
export HARNESS_LAB_DATA_DIR="$DATA_DIR"
export UV_PROJECT_ENVIRONMENT="$VENV_DIR"
export UV_CACHE_DIR="$CACHE_DIR"

# uv sync dans le dossier du projet ; stdin vide, car `curl | bash` y lit la suite de ce script.
sync_env() { (cd "$INSTALL_DIR" && uv sync --locked "$@" </dev/null); }

# -- Place libre, verifiee avant tout telechargement ; ce qui est deja present ne compte pas.
NEED_MB=0
if [ ! -f "$VENV_DIR/pyvenv.cfg" ]; then NEED_MB=$((NEED_MB + BASE_MB)); fi
if [ ! -f "$MODEL_PATH" ]; then NEED_MB=$((NEED_MB + QWEN_MB)); fi
if [ -n "$SELECTED" ]; then
    while IFS='|' read -r _ file size _; do
        # « 0,5 Go » vaut 5 dixiemes, donc 500 Mo (10# : « 05 » n'est pas un nombre octal).
        tenths="${size% Go}"
        tenths="${tenths/,/}"
        if [ ! -f "$MODELS_DIR/$file" ]; then NEED_MB=$((NEED_MB + 10#$tenths * 100)); fi
    done <<< "$SELECTED"
fi
WITH_WITNESS="$FULL"
WITH_EXTRAS="$FULL"
TIGHT_EXTRAS=""
FREE_MB="$(free_mb "$DATA_DIR")"
if [ -z "$FREE_MB" ]; then
    echo "Attention : place libre illisible pour $DATA_DIR, verification ignoree." >&2
else
    if [ "$FREE_MB" -lt "$NEED_MB" ]; then
        echo "Espace disque insuffisant pour $DATA_DIR : $NEED_MB Mo necessaires, $FREE_MB Mo libres. Liberez de la place ou choisissez un autre dossier avec HARNESS_LAB_DATA_DIR." >&2
        exit 1
    fi
    if [ -n "$FULL" ]; then
        if [ ! -f "$WITNESS_PATH" ]; then
            WITNESS_MB=$((WITNESS_BYTES / 1048576 + 1))
            if [ "$FREE_MB" -lt $((NEED_MB + WITNESS_MB)) ]; then
                WITH_WITNESS=""
                add_missing "Modele temoin"
            else
                NEED_MB=$((NEED_MB + WITNESS_MB))
            fi
        fi
        if [ "$FREE_MB" -lt $((NEED_MB + EXTRAS_MB)) ]; then TIGHT_EXTRAS=1; fi
    fi
fi

# -- Base : son echec arrete l'installation.
echo "Installation de la base..."
if ! sync_env --inexact; then
    echo "L'installation de la base a echoue (uv sync)." >&2
    exit 1
fi

# -- Place trop juste pour les composants : certains sont peut-etre deja installes, uv le dit sans
#    rien telecharger (apres la base, qu'une mise a jour de HarnessLab change aussi).
if [ -n "$TIGHT_EXTRAS" ]; then
    while IFS='|' read -r extra label; do
        if ! sync_env --extra "$extra" --inexact --check -qq; then
            WITH_EXTRAS=""
            add_missing "$label"
        fi
    done <<< "$EXTRAS"
fi
if [ -n "$MISSING" ]; then
    echo "Attention : espace disque insuffisant pour l'installation complete ($FREE_MB Mo libres). Non installe ou non mis a jour : $MISSING." >&2
fi

# -- Modele Qwen : telecharge si absent (idempotent).
mkdir -p "$MODELS_DIR"
if [ ! -f "$MODEL_PATH" ]; then
    echo "Telechargement du modele Qwen (1,3 Go)..."
    # Telechargement vers .part puis renommage : une coupure ne laisse pas un faux modele.
    curl -fL -o "$MODEL_PATH.part" "$QWEN_URL"
    verify_sha256 "$MODEL_PATH.part" "$QWEN_SHA256"
    mv -f "$MODEL_PATH.part" "$MODEL_PATH"
else
    echo "Modele Qwen deja present, pas de nouveau telechargement."
fi

# -- Modeles facultatifs (HARNESS_LAB_MODELS) : telecharges si absents, verifies par empreinte.
if [ -n "$SELECTED" ]; then
    while IFS='|' read -r id file size _ sha url; do
        path="$MODELS_DIR/$file"
        if [ ! -f "$path" ]; then
            echo "Telechargement du modele $id ($size)..."
            curl -fL -o "$path.part" "$url"
            verify_sha256 "$path.part" "$sha"
            mv -f "$path.part" "$path"
        else
            echo "Modele $id deja present, pas de nouveau telechargement."
        fi
    done <<< "$SELECTED"
fi

# -- Composants facultatifs : tous d'un coup ; en cas d'echec, un essai par composant, en cumulant
#    ceux deja reussis. --inexact : rien de deja installe n'est retire.
if [ -n "$WITH_EXTRAS" ]; then
    echo "Installation des composants facultatifs (environ 1,3 Go la premiere fois)..."
    if ! sync_env --all-extras --inexact; then
        echo "Installation groupee impossible : essai composant par composant..."
        DONE=""
        while IFS='|' read -r extra label; do
            echo "Composant : $label..."
            # $DONE sans guillemets : une suite de « --extra nom », sans espace dans les noms.
            if sync_env $DONE --extra "$extra" --inexact; then
                DONE="$DONE --extra $extra"
            else
                add_missing "$label"
            fi
        done <<< "$EXTRAS"
    fi
fi

# -- Modele temoin de l'atelier LLM : facultatif, verifie par empreinte.
if [ -n "$WITH_WITNESS" ]; then
    if [ ! -f "$WITNESS_PATH" ]; then
        echo "Telechargement du modele temoin (378 Mo)..."
        # verify_sha256 sort du script en cas d'ecart : sous-shell, pour continuer sans le temoin.
        if curl -fL -o "$WITNESS_PATH.part" "$WITNESS_URL" \
            && (verify_sha256 "$WITNESS_PATH.part" "$WITNESS_SHA256") \
            && mv -f "$WITNESS_PATH.part" "$WITNESS_PATH"; then
            :
        else
            echo "Attention : modele temoin non installe." >&2
            rm -f "$WITNESS_PATH.part"
            add_missing "Modele temoin"
        fi
    else
        echo "Modele temoin deja present, pas de nouveau telechargement."
    fi
fi

# -- Bilan, avant le lancement (qui occupe le terminal jusqu'a la fermeture).
echo
if [ -n "$MISSING" ]; then
    echo "Installation terminee. Il manque : $MISSING."
    echo "HarnessLab fonctionne sans, et l'application proposera de l'installer. Vous pouvez aussi relancer ce script (avec --minimal pour ne plus essayer)."
elif [ -n "$FULL" ]; then
    echo "Installation complete terminee."
else
    echo "Installation legere terminee (base et modele Qwen)."
fi

if [ -z "$NO_LAUNCH" ]; then
    echo "Lancement de HarnessLab..."
    (cd "$INSTALL_DIR" && uv run harness-lab)
fi

echo
echo "Pour relancer HarnessLab plus tard : reexecutez install.sh dans ce dossier."
