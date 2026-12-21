// Brisa OS — Firefox mais leve para 4 GB de RAM (padrões do sistema; dá para mudar em about:config).
pref("browser.tabs.unloadOnLowMemory", true);
pref("dom.ipc.processCount", 1);
pref("browser.sessionhistory.max_total_viewers", 2);
pref("browser.cache.memory.capacity", 32768);
pref("browser.sessionstore.interval", 120000);
pref("media.ffmpeg.vaapi.enabled", true);
pref("gfx.webrender.all", true);
pref("apz.gtk.kinetic_scroll.enabled", true);
pref("widget.disable-swipe-tracker", false);
pref("browser.shell.checkDefaultBrowser", false);
// Compartilhar abas: "Enviar abas" entre computadores e celular via Firefox Sync.
pref("identity.fxaccounts.enabled", true);
pref("services.sync.engine.tabs", true);
pref("dom.ipc.processCount.webIsolated", 1);
pref("extensions.webextensions.remote", false);
pref("browser.tabs.min_inactive_duration_before_unload", 600000);
