// vkbd: press key combos on ONE Wayland compositor through a virtual keyboard
// (zwp_virtual_keyboard_v1), for live109.py. The keys go through that
// compositor's input path like a real keyboard's, so its binds see them.
//
//   vkbd SOCKET COMBO...       e.g. vkbd /run/user/1000/wayland-2 super+alt+k Escape
//
// SOCKET is the nested Hyprland's Wayland socket, as an absolute path; live109.py
// refuses to pass the outer session's. A COMBO is modifiers (super, ctrl, alt,
// shift) and one key by its keysym name on the us layout, joined by +. Each is
// pressed and released in turn: modifiers down, key down, key up, modifiers up.
//
// Build into the harness directory (live109.py does it when vkbd is missing):
//   cc -O2 -o "$H/vkbd" vkbd.c $(pkg-config --cflags --libs wayland-client xkbcommon)
//
// The protocol's two interfaces are written out here instead of generated, so
// no protocol XML is needed.

#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <sys/mman.h>
#include <unistd.h>
#include <wayland-client.h>
#include <xkbcommon/xkbcommon.h>

extern const struct wl_interface zwp_virtual_keyboard_v1_interface;

static const struct wl_interface* create_types[] = {&wl_seat_interface, &zwp_virtual_keyboard_v1_interface};
static const struct wl_message    manager_requests[] = {{"create_virtual_keyboard", "on", create_types}};
const struct wl_interface         zwp_virtual_keyboard_manager_v1_interface = {
    "zwp_virtual_keyboard_manager_v1", 1, 1, manager_requests, 0, NULL};

static const struct wl_interface* null_types[] = {NULL, NULL, NULL, NULL};
static const struct wl_message    keyboard_requests[] = {
    {"keymap", "uhu", null_types}, {"key", "uuu", null_types}, {"modifiers", "uuuu", null_types}, {"destroy", "", null_types}};
const struct wl_interface zwp_virtual_keyboard_v1_interface = {"zwp_virtual_keyboard_v1", 1, 4, keyboard_requests, 0, NULL};

enum { KEYMAP, KEY, MODIFIERS, DESTROY };

static struct wl_seat*  seat;
static struct wl_proxy* manager;

static void global(void* data, struct wl_registry* reg, uint32_t name, const char* iface, uint32_t version) {
    if (!strcmp(iface, "wl_seat") && !seat)
        seat = wl_registry_bind(reg, name, &wl_seat_interface, 1);
    else if (!strcmp(iface, "zwp_virtual_keyboard_manager_v1"))
        manager = wl_registry_bind(reg, name, &zwp_virtual_keyboard_manager_v1_interface, 1);
}
static void                              global_remove(void* data, struct wl_registry* reg, uint32_t name) {}
static const struct wl_registry_listener registry_listener = {global, global_remove};

static struct xkb_keymap* keymap;
static struct wl_proxy*   kbd;
static struct wl_display* display;
static uint32_t           now;

static void send_key(uint32_t evdev, int down) {
    wl_proxy_marshal_flags(kbd, KEY, NULL, 1, 0, now++, evdev, down ? 1 : 0);
    wl_display_roundtrip(display);
    usleep(30000);
}

static void send_mods(uint32_t depressed) {
    wl_proxy_marshal_flags(kbd, MODIFIERS, NULL, 1, 0, depressed, 0, 0, 0);
    wl_display_roundtrip(display);
}

// The evdev code of the key whose first level on group 0 is `sym`, or 0.
static uint32_t code_of(xkb_keysym_t sym) {
    for (xkb_keycode_t kc = xkb_keymap_min_keycode(keymap); kc <= xkb_keymap_max_keycode(keymap); kc++) {
        const xkb_keysym_t* syms;
        int                 n = xkb_keymap_key_get_syms_by_level(keymap, kc, 0, 0, &syms);
        for (int i = 0; i < n; i++)
            if (syms[i] == sym)
                return kc - 8;
    }
    return 0;
}

static const struct {
    const char* name;
    const char* xkb_mod;
    const char* keysym;
} MODS[] = {{"super", XKB_MOD_NAME_LOGO, "Super_L"}, {"ctrl", XKB_MOD_NAME_CTRL, "Control_L"},
            {"alt", XKB_MOD_NAME_ALT, "Alt_L"}, {"shift", XKB_MOD_NAME_SHIFT, "Shift_L"}};

static int press(char* combo) {
    uint32_t mods[4], nmods = 0, mask = 0, key = 0;
    for (char* part = strtok(combo, "+"); part; part = strtok(NULL, "+")) {
        int found = 0;
        for (size_t i = 0; i < sizeof(MODS) / sizeof(MODS[0]); i++) {
            if (strcasecmp(part, MODS[i].name))
                continue;
            mods[nmods++] = code_of(xkb_keysym_from_name(MODS[i].keysym, 0));
            mask |= 1u << xkb_keymap_mod_get_index(keymap, MODS[i].xkb_mod);
            found = 1;
        }
        if (!found) {
            key = code_of(xkb_keysym_from_name(part, XKB_KEYSYM_CASE_INSENSITIVE));
            if (!key) {
                fprintf(stderr, "vkbd: no key %s on the us layout\n", part);
                return 1;
            }
        }
    }
    uint32_t held = 0;
    for (uint32_t i = 0; i < nmods; i++)
        send_key(mods[i], 1);
    held = mask;
    send_mods(held);
    send_key(key, 1);
    send_key(key, 0);
    for (uint32_t i = nmods; i-- > 0;)
        send_key(mods[i], 0);
    send_mods(0);
    return 0;
}

int main(int argc, char** argv) {
    if (argc < 3 || argv[1][0] != '/') {
        fprintf(stderr, "usage: vkbd /ABSOLUTE/WAYLAND-SOCKET COMBO...\n");
        return 2;
    }
    display = wl_display_connect(argv[1]);
    if (!display) {
        fprintf(stderr, "vkbd: can't connect to %s\n", argv[1]);
        return 1;
    }
    struct wl_registry* reg = wl_display_get_registry(display);
    wl_registry_add_listener(reg, &registry_listener, NULL);
    wl_display_roundtrip(display);
    if (!seat || !manager) {
        fprintf(stderr, "vkbd: no seat or no zwp_virtual_keyboard_manager_v1\n");
        return 1;
    }

    struct xkb_context*    ctx   = xkb_context_new(XKB_CONTEXT_NO_ENVIRONMENT_NAMES);
    struct xkb_rule_names  names = {"evdev", "pc105", "us", "", ""};
    keymap                       = xkb_keymap_new_from_names(ctx, &names, 0);
    char*  text                  = xkb_keymap_get_as_string(keymap, XKB_KEYMAP_FORMAT_TEXT_V1);
    size_t size                  = strlen(text) + 1;
    int    fd                    = memfd_create("vkbd-keymap", MFD_CLOEXEC);
    if (fd < 0 || write(fd, text, size) != (ssize_t)size) {
        perror("vkbd: keymap");
        return 1;
    }

    kbd = wl_proxy_marshal_flags(manager, 0, &zwp_virtual_keyboard_v1_interface, 1, 0, seat, NULL);
    wl_proxy_marshal_flags(kbd, KEYMAP, NULL, 1, 0, XKB_KEYMAP_FORMAT_TEXT_V1, fd, (uint32_t)size);
    wl_display_roundtrip(display);
    usleep(100000);

    int rc = 0;
    for (int i = 2; i < argc && !rc; i++) {
        rc = press(argv[i]);
        usleep(200000);
    }
    wl_proxy_marshal_flags(kbd, DESTROY, NULL, 1, WL_MARSHAL_FLAG_DESTROY);
    wl_display_roundtrip(display);
    wl_display_disconnect(display);
    return rc;
}
