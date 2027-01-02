/**
 * Whether /download offers the app for Linux (KAN-860). Off until the first
 * Linux packages are published, which waits for its own approval
 * (.github/CLAUDE.md, "Linux packages"): each command here fails before that.
 *
 * Off, the page is as it was: no Download for Linux button in the hero and no
 * Install on Linux section (page.tsx, ./linux-installs.tsx). Set it to true to
 * bring both at once, once a clean computer of each distro has installed the
 * published package by the page's own steps.
 */
export const LINUX_LIVE = false;
