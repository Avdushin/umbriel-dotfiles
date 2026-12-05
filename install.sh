#!/usr/bin/env bash
set -Eeuo pipefail
umask 077

repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
profile=portable
apps=0
plan=0
for arg in "$@"; do
    case "$arg" in
        --three-monitors) profile=three-monitors ;;
        --apps) apps=1 ;;
        --plan) plan=1 ;;
        --help|-h) echo 'Usage: bash install.sh [--apps] [--three-monitors] [--plan]'; exit 0 ;;
        *) echo "Unknown option: $arg" >&2; exit 2 ;;
    esac
done
fail() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }
read_packages() { awk 'NF && $1 !~ /^#/ {print $1}' "$1"; }
mapfile -t packages < <(read_packages "$repo/packages.txt")
mapfile -t aur < <(read_packages "$repo/aur-packages.txt")
if (( apps )); then packages+=(discord telegram-desktop spotify-launcher calcurse neovim fastfetch cava); fi
printf 'Profile: %s\nPackages: %s\nAUR: %s\n' "$profile" "${packages[*]}" "${aur[*]}"
printf 'Luciole: Extra if available, otherwise luciole-git.\n'
(( ! plan )) || exit 0
[[ $EUID -ne 0 ]] || fail 'Run as your regular user, not root.'
[[ -f /etc/arch-release ]] || fail 'This installer requires Arch Linux.'
config=${XDG_CONFIG_HOME:-$HOME/.config}
state=${XDG_STATE_HOME:-$HOME/.local/state}
[[ $config == "$HOME/.config" ]] || fail 'This profile expects the standard XDG config directory (~/.config).'
[[ -z ${NOCTALIA_CONFIG_HOME:-} && -z ${NOCTALIA_STATE_HOME:-} ]] || fail 'Unset custom NOCTALIA_CONFIG_HOME / NOCTALIA_STATE_HOME first.'
check_targets() {
    local path
    for path in "$config/umbriel" "$config/noctalia" "$config/ghostty" "$state/noctalia/settings.toml"; do
        if [[ -e $path || -L $path ]]; then
            fail "Existing configuration: $path. Back it up and move it aside before installation."
        fi
    done
}
check_targets
printf '\nThis performs an Arch package upgrade and installs desktop dotfiles.\n'
read -r -p 'Continue? [y/N] ' answer
[[ $answer == [yY] ]] || exit 0
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
sudo pacman -Syu --needed "${packages[@]}"
if command -v paru >/dev/null 2>&1; then helper=paru
elif command -v yay >/dev/null 2>&1; then helper=yay
else
    git clone https://aur.archlinux.org/paru.git "$work/paru"
    printf '\nReview the AUR helper PKGBUILD and source URLs:\n'
    cat "$work/paru/PKGBUILD"
    read -r -p 'Build and install paru? [y/N] ' answer
    [[ $answer == [yY] ]] || fail 'AUR helper required.'
    (cd "$work/paru" && makepkg -si)
    helper=paru
fi
if pacman -Si extra/luciole >/dev/null 2>&1; then
    sudo pacman -S --needed extra/luciole
else
    aur+=(luciole-git)
fi
"$helper" -S --needed "${aur[@]}"
for cmd in umbriel start-umbriel noctalia luciole ghostty chezmoi python3 grim slurp wl-copy gio; do
    command -v "$cmd" >/dev/null || fail "Missing command: $cmd"
done

# Render only this repository into an isolated destination, not the user's
# existing chezmoi source or configuration. Validate before copying.
mkdir -p "$work/control" "$work/stage"
: > "$work/control/chezmoi.toml"
chezmoi --config "$work/control/chezmoi.toml" --source "$repo" \
    --destination "$work/stage" apply --exclude=scripts
staged="$work/stage/.config"
if [[ $profile == three-monitors ]]; then
    cp -- "$repo/profiles/three-monitors/umbriel.toml" "$staged/umbriel/config.toml"
    cp -- "$repo/profiles/three-monitors/noctalia.toml" "$staged/noctalia/config.toml"
fi
umbriel -c "$staged/umbriel/config.toml" config validate
noctalia config validate "$staged/noctalia"
check_targets
mkdir -p "$config"
for dir in umbriel noctalia ghostty; do
    cp -a -- "$staged/$dir" "$config/$dir"
done
sudo systemctl enable --now bluetooth.service
printf '\nInstalled. Log in to a TTY and run: start-umbriel\n'
