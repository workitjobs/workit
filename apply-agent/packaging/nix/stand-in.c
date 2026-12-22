/* Stands in for the compiled app in check.nix: it links what the bundled PyGObject links, and loads by name what
   pywebview loads. With --worker-host it is the relay, which Chrome starts with no wrapper. */
#include <gio/gio.h>
#include <girepository.h>
#include <string.h>
#include <unistd.h>

static void need(const char *namespace, const char *version, const char *symbol) {
  GError *error = NULL;
  gpointer found;
  GITypelib *typelib = g_irepository_require(NULL, namespace, version, 0, &error);
  if (!typelib) g_error("%s", error->message);
  if (!g_typelib_symbol(typelib, symbol, &found)) g_error("%s: no %s", namespace, symbol);
}

int main(int argc, char **argv) {
  char program[4096] = {0};
  if (readlink("/proc/self/exe", program, sizeof program - 1) < 0) return 1;
  g_print("program %s\n", program);
  if (argc > 1 && !strcmp(argv[1], "--worker-host")) return 0;

  need("Gtk", "3.0", "gtk_window_new");
  need("WebKit2", "4.1", "webkit_web_view_get_type");
  if (!g_tls_backend_supports_tls(g_tls_backend_get_default())) g_error("no TLS: every https page would fail");
  GSettingsSchemaSource *schemas = g_settings_schema_source_get_default();
  for (const char **id = (const char *[]){"org.gnome.desktop.interface", "org.gtk.Settings.FileChooser", NULL}; *id; id++)
    if (!schemas || !g_settings_schema_source_lookup(schemas, *id, TRUE)) g_error("no GSettings schema %s", *id);
  for (const char **name = (const char *[]){"google-chrome", "notify-send", "xdg-open", "systemd-inhibit", "tail",
                                            "wl-copy", NULL}; *name; name++) {
    char *path = g_find_program_in_path(*name);
    if (!path) g_error("no %s on the PATH", *name);
    g_print("%s %s\n", *name, path);
  }
  if (!g_file_test(g_getenv("PLAYWRIGHT_NODEJS_PATH"), G_FILE_TEST_IS_EXECUTABLE)) g_error("no Node");
  if (g_getenv("LD_LIBRARY_PATH")) g_error("LD_LIBRARY_PATH would reach the student's Chrome");
  if (argc > 1) g_print("argument %s\n", argv[1]);
  return 0;
}
