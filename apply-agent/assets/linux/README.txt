WorkIt for Linux

1. Install Google Chrome, and the system libraries WorkIt uses:
     Ubuntu   sudo apt install gir1.2-webkit2-4.1 gir1.2-gtk-3.0 libgirepository-1.0-1 glib-networking
     Fedora   sudo dnf install webkit2gtk4.1 gtk3 gobject-introspection glib-networking
     Arch     sudo pacman -S webkit2gtk-4.1 gtk3 gobject-introspection-runtime glib-networking
2. Put this folder where it will stay, then run ./add-to-menu.sh in it. It adds WorkIt to your
   apps menu, and lets your browser hand WorkIt its sign-in link. Without it you can't sign in.
3. Open WorkIt from your apps menu, or run ./workit-auto-apply.

This copy doesn't update itself: to update, replace the folder with a newer one.
To take WorkIt out of your menu, run ./add-to-menu.sh --remove.
The license is legal/EULA.txt. The other software in WorkIt is in dist/THIRD-PARTY-NOTICES.txt.
