// Which computer the window runs on, and the words that name it: the one place the page asks. The web view's own
// `navigator.platform` says it (WKWebView "MacIntel", WebKitGTK "Linux x86_64"), so no screen waits on Apply for it.
export const MAC = /^Mac/.test(navigator.platform);
export const LINUX = /^Linux/.test(navigator.platform);

export const words = (linux: boolean) =>
  linux ? { computer: "computer", keyring: "keyring" } : { computer: "Mac", keyring: "Keychain" };

/** "this Mac" is `this ${COMPUTER}`, and "your Keychain" is `your ${KEYRING}`. Python's own words: apply/os_words.py. */
export const { computer: COMPUTER, keyring: KEYRING } = words(LINUX);
