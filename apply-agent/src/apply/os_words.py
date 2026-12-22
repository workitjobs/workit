"""What the student's computer and its keychain are called in the words Apply shows them (KAN-860), by `system`
(sys.platform's "linux", else the Mac's words). The window's page has its own for the words it writes itself:
window/src/os.ts. PRIVACY_NOTICE and the EULA are legal text, which the team words, so they don't read this."""

import sys


def computer(system: str | None = None) -> str:
    return "this computer" if (system or sys.platform) == "linux" else "this Mac"


def keychain(system: str | None = None) -> str:
    return "your keyring" if (system or sys.platform) == "linux" else "Keychain"
