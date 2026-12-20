// Brisa OS — preferências do Firefox para tablet com 4 GB de RAM.
// Este arquivo é recopiado a cada abertura; personalize em about:config.

// --- Toque e Wayland ---
user_pref("dom.w3c_touch_events.enabled", 1);
user_pref("apz.allow_zooming", true);
user_pref("apz.gtk.kinetic_scroll.enabled", true);
user_pref("apz.overscroll.enabled", true);
user_pref("browser.gesture.swipe.left", "Browser:BackOrBackDuplicate");
user_pref("browser.gesture.swipe.right", "Browser:ForwardOrForwardDuplicate");
user_pref("widget.use-xdg-desktop-portal.file-picker", 1);
user_pref("ui.key.menuAccessKeyFocuses", false);

// --- Aparência ---
user_pref("toolkit.legacyUserProfileCustomizations.stylesheets", true);
user_pref("browser.tabs.inTitlebar", 1);
user_pref("browser.toolbars.bookmarks.visibility", "never");
user_pref("layout.css.prefers-color-scheme.content-override", 2);
user_pref("browser.startup.homepage", "file:///usr/share/brisa/home/index.html");
user_pref("browser.newtabpage.enabled", false);

// --- Memória (4 GB) ---
user_pref("dom.ipc.processCount", 4);
user_pref("dom.ipc.processCount.webIsolated", 2);
user_pref("browser.tabs.unloadOnLowMemory", true);
user_pref("browser.low_commit_space_threshold_mb", 600);
user_pref("browser.sessionhistory.max_total_viewers", 2);
user_pref("browser.cache.memory.capacity", 65536);
user_pref("browser.cache.disk.capacity", 262144);
user_pref("browser.sessionstore.interval", 60000);
user_pref("image.mem.decode_bytes_at_a_time", 32768);

// --- Vídeo com aceleração de hardware (quando a GPU permitir) ---
user_pref("media.ffmpeg.vaapi.enabled", true);
user_pref("gfx.webrender.all", true);

// --- Sem distrações ---
user_pref("browser.aboutConfig.showWarning", false);
user_pref("browser.shell.checkDefaultBrowser", false);
user_pref("extensions.pocket.enabled", false);
user_pref("browser.vpn_promo.enabled", false);
user_pref("identity.fxaccounts.toolbar.defaultVisible", false);
