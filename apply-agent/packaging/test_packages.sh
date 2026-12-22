#!/usr/bin/env bash
# Install, upgrade and remove the package for real (KAN-1098, KAN-1099), as root in a throwaway container only: linux-packages.yml
# runs it in each distro's own image. The app is a stand-in and the keys are made here, so it needs no secret.
#
#   packaging/test_packages.sh deb|rpm
set -euo pipefail

format=$1
[ "${CI:-}" = true ] && [ "$(id -u)" = 0 ] || { echo "Run this in a CI container only." >&2; exit 1; }
cd "$(dirname "$0")/.."

export DEBIAN_FRONTEND=noninteractive
name=workit-auto-apply
app=/opt/$name
work=$(mktemp -d)
site=/srv/workit # readable by apt's own user
data="/home/student/.local/share/WorkIt Auto Apply/records.json"

fail() { echo "FAILED: $*" >&2; exit 1; }
has() { [ -e "$1" ] || [ -L "$1" ] || fail "$1 isn't there"; }
gone() { [ ! -e "$1" ] && [ ! -L "$1" ] || fail "$1 is still there"; }
runs() { [ "$($name)" = "$1" ] || fail "the program isn't $1"; }
claims() { grep -qs "^x-scheme-handler/$name=.*$name.desktop" /usr/share/applications/mimeinfo.cache; }

# A throwaway key in a gpg home of its own: make_key <who>
make_key() {
    mkdir -m 700 "$work/$1"
    GNUPGHOME=$work/$1 gpg --batch --quiet --passphrase '' --quick-generate-key "$1 (throwaway)" rsa3072 sign 1d
    GNUPGHOME=$work/$1 gpg --batch --armor --export > "$work/$1.asc"
}

# Build a release and make it the repository's only one: release <version> <release> <who signs>
release() {
    local tarball out="$work/packages/$1-$2"
    tarball=$(python3 tests/stand_in_tarball.py "$1" "$work/tarballs")
    python3 packaging/build_packages.py "$tarball" --format "$format" --channel staging --release "$2" \
        --key "$work/workit.asc" --repository "file://$site" --out "$out"
    rm -rf "$site"
    GNUPGHOME=$work/$3 bash packaging/make_repository.sh "$format" "$out"/*."$format" "$work/$3.asc" "$site"
    chmod -R a+rX "$site"
}

case "$format" in
    deb)
        source_file=/etc/apt/sources.list.d/$name.sources
        install_download() { apt-get install -y "$site/$name.deb"; }
        update() { apt-get update && apt-get install -y --only-upgrade "$name"; }
        remove() { apt-get remove -y "$name"; }
        ;;
    rpm)
        source_file=/etc/yum.repos.d/$name.repo
        # Fedora 45 installs no package whose key rpm doesn't hold, a downloaded one too.
        install_download() { rpm --import "$site/workit-archive-key.asc" && dnf install -y "$site/$name.rpm"; }
        update() { dnf upgrade -y --refresh "$name"; }
        # dnf takes the app's dependencies away with it. A desktop keeps desktop-file-utils, whose trigger drops the link.
        remove() { dnf mark user -y desktop-file-utils && dnf remove -y "$name"; }
        ;;
    *) fail "no package of format $format" ;;
esac

make_key workit
make_key stranger
mkdir -p "${data%/*}"
echo '{}' > "$data"

echo "== Install the downloaded package"
release 1.0.0 1 workit
install_download
runs 1.0.0
has "$source_file"
has "$app/a folder/[odd] name"
claims || fail "the desktop doesn't list the workit-auto-apply:// link"
for file in WebKit2-4.1.typelib Gtk-3.0.typelib Secret-1.typelib libgirepository-1.0.so.1; do
    [ -n "$(find /usr/lib /usr/lib64 -name "$file" -print -quit)" ] || fail "no $file: a dependency is missing"
done
for program in notify-send xdg-open systemd-inhibit tail; do
    command -v "$program" > /dev/null || fail "no $program: a dependency is missing"
done
if [ "$format" = deb ]; then # the key signs WorkIt's repository only
    ! grep -rqs WorkIt /etc/apt/trusted.gpg.d /etc/apt/trusted.gpg || fail "the key is in apt's own keyring"
fi

echo "== The next build of the same version, then the next version, arrive as updates"
echo "# the student's own line" >> "$source_file"
release 1.0.0 2 workit
update
case "$format" in
    deb) [ "$(dpkg-query -W -f '${Version}' $name)" = 1.0.0-2 ] || fail "1.0.0-2 didn't arrive" ;;
    rpm) [ "$(rpm -q --qf '%{VERSION}-%{RELEASE}' $name)" = 1.0.0-2 ] || fail "1.0.0-2 didn't arrive" ;;
esac
release 1.1.0 3 workit
update
runs 1.1.0
[ "$(cat $app/VERSION)" = 1.1.0 ] || fail "VERSION is stale"
gone "$app/lib/only-in-1.0.0.so"
grep -q "the student's own line" "$source_file" || fail "the upgrade undid the student's change to $source_file"
claims || fail "the upgrade lost the workit-auto-apply:// link"

echo "== A repository that another key signed is refused"
release 1.2.0 4 stranger
update || true
runs 1.1.0

echo "== Remove it"
remove
for path in "$app" /usr/bin/$name /usr/share/applications/$name.desktop \
    /usr/share/icons/hicolor/512x512/apps/$name.png "$source_file"; do
    gone "$path"
done
# rpm keeps a source the student changed as .rpmsave, which dnf doesn't read.
left=$(find /etc /usr/share -iname '*workit*' ! -name '*.rpmsave')
[ -z "$left" ] || fail "left behind: $left"
! claims || fail "the desktop still lists the workit-auto-apply:// link"
[ "$(cat "$data")" = '{}' ] || fail "the student's data changed"

echo "== Install it again, as a student who comes back"
release 1.2.0 5 workit
install_download
runs 1.2.0
has "$source_file"
echo "Passed."
