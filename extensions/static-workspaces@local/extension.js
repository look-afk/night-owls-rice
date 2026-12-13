import Clutter from 'gi://Clutter';
import GLib from 'gi://GLib';
import GDesktopEnums from 'gi://GDesktopEnums';
import Gio from 'gi://Gio';
import Meta from 'gi://Meta';

import * as Background from 'resource:///org/gnome/shell/ui/background.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

// Zero-based workspace index -> fixed wallpaper. Workspace 0 stays dynamic.
const STATIC_WALLPAPERS = new Map([
    [1, 'file:///home/look/.projects/Wallpapers/static/bw-deathnote-1920x1080.jpg'],
    [2, 'file:///home/look/.projects/Wallpapers/static/bw-chainsawman-3840x2160.jpg'],
]);

// snap-action picker (Super+Z GUI): place it bottom-right. Wayland clients
// cannot position themselves and Mutter has no wlr-layer-shell, so the
// compositor moves it. Same logic/flag as the standalone snap-corner@local
// extension, duplicated here so it also works without a re-login.
const SNAP_APP_ID = 'local.look.SnapAction';
const SNAP_TITLE = 'Snap';
const SNAP_MARGIN = 14;

const PANEL_BACKGROUND_SOURCE_NAME = 'bms-panel-blurred-widget-source';
const DASH_BACKGROUND_SOURCE_NAME = 'bms-dash-blurred-widget-source';
const CONTROLLED_BACKGROUND_SOURCE_NAMES = new Set([
    PANEL_BACKGROUND_SOURCE_NAME,
    DASH_BACKGROUND_SOURCE_NAME,
]);

export default class StaticWorkspaceWallpapers extends Extension {
    enable() {
        console.log('[snap-corner] static-workspaces enabled, snap placement active');
        this._overlays = new Map();
        this._desktopSettings = new Gio.Settings({
            schema_id: 'org.gnome.desktop.background',
        });

        this._workspaceSwitchedId = global.workspace_manager.connect(
            'workspace-switched',
            () => this._refresh());

        this._snapTimeouts = new Set();
        this._snapWindowCreatedId = global.display.connect('window-created',
            (_display, window) => this._maybePlaceSnapWindow(window));
        for (const actor of global.get_window_actors())
            this._maybePlaceSnapWindow(actor.meta_window);

        this._monitorsChangedId = Main.layoutManager.connect(
            'monitors-changed',
            () => this._rebuild());

        // Blur my Shell creates a second, independent wallpaper copy for the
        // transparent panel. Point that copy at this workspace's fixed wallpaper
        // on workspaces which are not dynamic, so workspace 0 cannot leak in.
        this._originalUpdateBackgroundActor =
            Background.BackgroundManager.prototype._updateBackgroundActor;
        const extension = this;
        Background.BackgroundManager.prototype._updateBackgroundActor = function () {
            const staticUri = extension._activeStaticUri();
            if (extension._isPanelBackgroundManager(this) && staticUri) {
                extension._setPanelStaticBackground(this, staticUri);
                return;
            }

            return extension._originalUpdateBackgroundActor.call(this);
        };

        this._rebuild();
    }

    disable() {
        if (this._snapWindowCreatedId) {
            global.display.disconnect(this._snapWindowCreatedId);
            this._snapWindowCreatedId = 0;
        }
        for (const id of this._snapTimeouts ?? [])
            GLib.source_remove(id);
        this._snapTimeouts?.clear();

        if (this._workspaceSwitchedId) {
            global.workspace_manager.disconnect(this._workspaceSwitchedId);
            this._workspaceSwitchedId = 0;
        }

        if (this._monitorsChangedId) {
            Main.layoutManager.disconnect(this._monitorsChangedId);
            this._monitorsChangedId = 0;
        }

        this._restorePanelBackgrounds();

        if (this._originalUpdateBackgroundActor) {
            Background.BackgroundManager.prototype._updateBackgroundActor =
                this._originalUpdateBackgroundActor;
            this._originalUpdateBackgroundActor = null;
        }

        this._destroyOverlays();
        this._desktopSettings = null;
    }

    _activeStaticUri() {
        const workspaceIndex = global.workspace_manager.get_active_workspace_index();
        return STATIC_WALLPAPERS.get(workspaceIndex) ?? null;
    }

    _isPanelBackgroundManager(manager) {
        return CONTROLLED_BACKGROUND_SOURCE_NAMES.has(manager?._container?.name);
    }

    _panelBackgroundManagers() {
        const shell = global.blur_my_shell;
        const panelActors = shell?._panel_blur?.actors_list ?? [];
        const dockSurfaces = shell?._dash_to_dock_blur?.dashes ?? [];

        return [...panelActors, ...dockSurfaces]
            .map(actors => actors.bg_manager)
            .filter(manager => manager && this._isPanelBackgroundManager(manager));
    }

    _setPanelStaticBackground(manager, uri) {
        if (manager._staticPanelBackgroundUri === uri)
            return;

        manager._staticPanelBackgroundUri = uri;

        if (manager._newBackgroundActor) {
            manager._newBackgroundActor.destroy();
            manager._newBackgroundActor = null;
        }

        const background = new Meta.Background({meta_display: global.display});
        const style = this._desktopSettings
            ? this._desktopSettings.get_enum('picture-options')
            : GDesktopEnums.BackgroundStyle.ZOOM;
        background.set_file(Gio.File.new_for_commandline_arg(uri), style);
        manager._staticPanelBackground = background;

        const actor = manager.backgroundActor;
        if (!actor)
            return;

        actor.remove_all_transitions();
        actor.opacity = 255;
        actor.content.background = background;
    }

    _restorePanelBackground(manager) {
        if (!manager._staticPanelBackgroundUri)
            return;

        manager._staticPanelBackgroundUri = null;
        manager._staticPanelBackground = null;

        if (manager.backgroundActor) {
            manager.backgroundActor.remove_all_transitions();
            manager.backgroundActor.opacity = 255;
        }

        if (this._originalUpdateBackgroundActor)
            this._originalUpdateBackgroundActor.call(manager);
    }

    _restorePanelBackgrounds() {
        for (const manager of this._panelBackgroundManagers())
            this._restorePanelBackground(manager);
    }

    _updatePanelBackgrounds() {
        const staticUri = this._activeStaticUri();

        for (const manager of this._panelBackgroundManagers()) {
            if (staticUri)
                this._setPanelStaticBackground(manager, staticUri);
            else
                this._restorePanelBackground(manager);
        }
    }

    _destroyOverlays() {
        if (!this._overlays)
            return;

        for (const actors of this._overlays.values()) {
            for (const actor of actors)
                actor.destroy();
        }
        this._overlays.clear();
    }

    _rebuild() {
        this._destroyOverlays();

        const style = this._desktopSettings
            ? this._desktopSettings.get_enum('picture-options')
            : GDesktopEnums.BackgroundStyle.ZOOM;

        for (const [workspaceIndex, uri] of STATIC_WALLPAPERS) {
            const actors = [];

            for (const monitor of Main.layoutManager.monitors) {
                const background = new Meta.Background({meta_display: global.display});
                background.set_file(Gio.File.new_for_commandline_arg(uri), style);

                const actor = new Meta.BackgroundActor({
                    meta_display: global.display,
                    monitor: monitor.index,
                    request_mode: Clutter.RequestMode.CONTENT_SIZE,
                    x_expand: false,
                    y_expand: false,
                });

                actor.content.set({
                    background,
                    vignette: false,
                    vignette_sharpness: 0.5,
                    brightness: 0.5,
                });

                actor.set_position(monitor.x, monitor.y);
                actor.set_size(monitor.width, monitor.height);
                actor.visible = false;

                // Keep the GObject alive as well as referenced by the actor.
                actor._staticBackground = background;

                Main.layoutManager._backgroundGroup.add_child(actor);
                Main.layoutManager._backgroundGroup.set_child_above_sibling(actor, null);
                actors.push(actor);
            }

            this._overlays.set(workspaceIndex, actors);
        }

        this._refresh();
    }

    _refresh() {
        if (!this._overlays)
            return;

        const activeWorkspace = global.workspace_manager.get_active_workspace_index();

        for (const [workspaceIndex, actors] of this._overlays) {
            const visible = activeWorkspace === workspaceIndex;
            for (const actor of actors)
                actor.visible = visible;
        }

        this._updatePanelBackgrounds();
    }

    _maybePlaceSnapWindow(window) {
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
                const matches = title === SNAP_TITLE || wmClass === SNAP_APP_ID;
                if (matches) {
                    console.log(`[snap-corner] candidate title="${title}" ` +
                        `wmClass="${wmClass}" mapped=${window.is_mapped?.()}`);
                    if (this._placeSnapWindow(window)) {
                        window._snapCornerPlaced = true;
                        return;
                    }
                } else if (window.is_mapped?.()) {
                    return; // settled and not ours
                }
                if (++tries < 30) {
                    const id = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 100, () => {
                        this._snapTimeouts?.delete(id);
                        attempt();
                        return GLib.SOURCE_REMOVE;
                    });
                    this._snapTimeouts?.add(id);
                } else if (matches) {
                    console.log('[snap-corner] giving up after retries');
                }
            };

            attempt();
        } catch (_e) {
            // Positioning must never break the static wallpaper logic.
        }
    }

    _placeSnapWindow(window) {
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

            const x = workArea.x + workArea.width - rect.width - SNAP_MARGIN;
            const y = workArea.y + workArea.height - rect.height - SNAP_MARGIN;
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
