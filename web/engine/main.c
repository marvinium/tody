#include <stdlib.h>
#include <emscripten.h>
#include "scheme.h"

static void abnormal_exit(void) { exit(70); }

EMSCRIPTEN_KEEPALIVE int tody_boot(void) {
  setenv("TODY_HOME", "/tody", 1);
  Sscheme_init(abnormal_exit);
  Sregister_boot_file("/boot/petite.boot");
  Sregister_boot_file("/boot/scheme.boot");
  Sregister_boot_file("/boot/tody.boot");
  Sbuild_heap(0, 0);
  return 0;
}

EMSCRIPTEN_KEEPALIVE int tody_start(int argc, const char *argv[]) {
  return Sscheme_start(argc, argv);
}
