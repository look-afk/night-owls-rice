import GLib from 'gi://GLib';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

const APP_ID = 'local.look.SnapAction';
const TITLE = 'Щелчок';
const MARGIN = 14;
const MAX_TRIES = 30;

export default class SnapCorner extends Extension {
    enable() {
        this._timeouts = new Set();
        this._windowCreatedId = global.display.connect('window-created',
            (_display, window) => this._maybePlace(window));

        // Window may already be open when the extension is first enabled.
        for (const actor of global.get_window_actors())
            this._maybePlace(actor.meta_window);
    }

    disable() {
        if (this._windowCreatedId) {
            global.display.disconnect(this._windowCreatedId);
            this._windowCreatedId = 0;
        }
        for (const id of this._timeouts ?? [])
            GLib.source_remove(id);
        this._timeouts?.clear();
        this._timeouts = null;
    }

    _maybePlace(window) {
        try {
            if (!window || window._snapCornerPlaced)
                return;

            // At window-created time a Wayland window may not have its
            // title/app-id yet, so re-check the match on every retry until
            // the window is mapped (then title/class are settled).
            let tries = 0;
            const attempt = () => {
                if (window._snapCornerPlaced)
                    return;
                const title = window.get_title?.() ?? '';
                const wmClass = window.get_wm_class?.() ?? '';
                const matches = title === TITLE || wmClass === APP_ID;
                if (matches) {
                    console.log(`[snap-corner] candidate title="${title}" ` +
                        `wmClass="${wmClass}" mapped=${window.is_mapped?.()}`);
                    if (this._place(window)) {
                        window._snapCornerPlaced = true;
                        return;
                    }
                } else if (window.is_mapped?.()) {
                    return; // settled and not ours
                }
                if (++tries < MAX_TRIES) {
                    const id = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 100, () => {
                        this._timeouts?.delete(id);
                        attempt();
                        return GLib.SOURCE_REMOVE;
                    });
                    this._timeouts?.add(id);
                } else if (matches) {
                    console.log('[snap-corner] giving up after retries');
                }
            };

            attempt();
        } catch (_e) {
            // Never let positioning break the shell session.
        }
    }

    _place(window) {
        try {
            const monitors = Main.layoutManager.monitors;
            const monitor = monitors[window.get_monitor()] ??
                Main.layoutManager.primaryMonitor;
            if (!monitor)
                return false;

            const workArea = monitor.work_area ?? monitor;
            const rect = window.get_frame_rect();
            if (!rect || rect.width <= 0 || rect.height <= 0)
                return false;

            const x = workArea.x + workArea.width - rect.width - MARGIN;
            const y = workArea.y + workArea.height - rect.height - MARGIN;
            window.move_frame(true, x, y);
            console.log(`[snap-corner] placed "${window.get_title?.()}" ` +
                `at ${x},${y} size ${rect.width}x${rect.height} ` +
                `workarea ${workArea.x},${workArea.y} ` +
                `${workArea.width}x${workArea.height}`);
            return true;
        } catch (_e) {
            return false;
        }
    }
}
