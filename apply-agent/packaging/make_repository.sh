#!/usr/bin/env bash
# Make a signed repository that holds one package, the newest (KAN-1098, KAN-1099):
#
#   packaging/make_repository.sh deb|rpm <package> <public key> <site folder>
#
# The site folder's content goes under the channel's REPOSITORIES address (build_packages.py). gpg must hold the private
# half of the public key, with no passphrase; it signs only with that key, the one the installed packages trust.
set -euo pipefail

format=$1 package=$2 key=$3 site=$4

fingerprint=$(gpg --batch --show-keys --with-colons "$key" | awk -F: '$1 == "fpr" && !found { print $10; found = 1 }')
[ -n "$fingerprint" ] || { echo "$key holds no key." >&2; exit 1; }
gpg --batch --list-secret-keys "$fingerprint" > /dev/null 2>&1 \
    || { echo "gpg doesn't hold the private half of $key." >&2; exit 1; }
mkdir -p "$site"

case "$format" in
    deb)
        state=$(mktemp -d)
        trap 'rm -rf "$state"' EXIT
        mkdir "$state/conf"
        # One suite: one build runs on every supported Ubuntu.
        cat > "$state/conf/distributions" <<EOF
Origin: WorkIt
Label: WorkIt
Suite: stable
Codename: stable
Architectures: amd64
Components: main
Description: WorkIt Auto Apply
SignWith: $fingerprint
EOF
        rm -rf "$site/deb"
        reprepro --basedir "$state" --outdir "$(realpath "$site")/deb" includedeb stable "$package"
        # reprepro can warn about a package, leave it out and still succeed.
        grep -q '^Package: workit-auto-apply$' "$site/deb/dists/stable/main/binary-amd64/Packages"
        gpg --batch --verify "$site/deb/dists/stable/InRelease"
        cp "$package" "$site/workit-auto-apply.deb" # the website's link
        ;;
    rpm)
        rm -rf "$site/rpm"
        mkdir "$site/rpm"
        cp "$package" "$site/rpm/"
        # rpm 4 reads the key's name from the first macro, rpm 6 from the second.
        rpmsign --define "_gpg_name $fingerprint" --define "_openpgp_sign_id $fingerprint" --addsign "$site"/rpm/*.rpm
        createrepo_c "$site/rpm"
        gpg --batch --local-user "$fingerprint" --armor --detach-sign "$site/rpm/repodata/repomd.xml"
        cp "$site"/rpm/*.rpm "$site/workit-auto-apply.rpm" # the website's link, signed: Fedora 45 refuses it otherwise
        ;;
    *)
        echo "No repository of format $format." >&2
        exit 1
        ;;
esac
cp "$key" "$site/workit-archive-key.asc"
