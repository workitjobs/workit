/**
 * How a student installs WorkIt for Linux on each distro (KAN-860), as
 * docs/linux_desktop.md (L13 to L15) and apply-agent/packaging/ have it;
 * linux.test.ts compares the names. x86_64 only.
 */
const PACKAGES = "https://downloads.workitjobs.ai/linux";

export type Step = { text: string; command?: string; link?: { label: string; href: string } };
export type Distro = {
  name: string;
  steps: Step[];
  /** How updates come, in one sentence. */
  updates: string;
  remove: string;
};

const CHROME: Step = {
  text: "Install Google Chrome, if you don't have it.",
  link: { label: "Get Google Chrome", href: "https://www.google.com/chrome/" },
};

/** The last step everywhere: an install ends in a terminal that names
 *  nothing to open, and the app is WorkIt in a launcher (its .desktop file)
 *  but workit-auto-apply in a terminal. The command is for a desktop with no
 *  launcher, as Sway can be. */
const OPEN: Step = {
  text: "Open WorkIt from your app launcher, or run it in a terminal.",
  command: "workit-auto-apply",
};

export const DISTROS: Distro[] = [
  {
    name: "Ubuntu 22.04 and 24.04",
    steps: [
      CHROME,
      {
        text: "Download the package.",
        link: { label: "Download the .deb", href: `${PACKAGES}/workit-auto-apply.deb` },
      },
      {
        text: "In a terminal, install it.",
        command: "sudo apt install ~/Downloads/workit-auto-apply.deb",
      },
      OPEN,
    ],
    updates: "Updates come with your system's.",
    remove: "sudo apt remove workit-auto-apply",
  },
  {
    // Two commands: dnf takes WorkIt's updates only once it has WorkIt's key.
    name: "Fedora",
    steps: [
      CHROME,
      {
        text: "In a terminal, add WorkIt's key.",
        command: `sudo rpm --import ${PACKAGES}/workit-archive-key.asc`,
      },
      {
        text: "Then install the app.",
        command: `sudo dnf install ${PACKAGES}/workit-auto-apply.rpm`,
      },
      OPEN,
    ],
    updates: "Updates come with your system's.",
    remove: "sudo dnf remove workit-auto-apply",
  },
  {
    name: "Arch Linux",
    steps: [
      {
        text: "Install it from the AUR with yay, or your own AUR helper. It brings Google Chrome.",
        command: "yay -S workit-auto-apply-bin",
      },
      OPEN,
    ],
    updates: "Updates come through your AUR helper, never pacman alone.",
    remove: "sudo pacman -R workit-auto-apply-bin",
  },
  {
    name: "NixOS",
    steps: [
      {
        text: "With flakes turned on, install it. It brings Google Chrome.",
        command: 'nix profile install "github:workitjobs/workit?dir=apply-agent"',
      },
      {
        text: "Then let your browser open its sign-in link.",
        command: "xdg-mime default workit-auto-apply.desktop x-scheme-handler/workit-auto-apply",
      },
      OPEN,
    ],
    updates: "To update, run nix profile upgrade apply-agent.",
    remove: "nix profile remove apply-agent",
  },
];
