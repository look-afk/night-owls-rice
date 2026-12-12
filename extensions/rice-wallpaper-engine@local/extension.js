// Rice Wallpaper Engine — меню режимов обоев по Super+Z (иконка в панели).
// Вся логика — ~/ricing/scripts/wallpaper-engine.py (зовётся через ~/.local/bin/rice-wallpaper-engine).
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';
import St from 'gi://St';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PanelMenu from 'resource:///org/gnome/shell/ui/panelMenu.js';
import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

const CLI = GLib.get_home_dir() + '/.local/bin/rice-wallpaper-engine';
const STATE_FILE = GLib.get_home_dir() + '/.config/rice-wallpaper/state.json';
const MODE_LABELS = {
    static: 'Статик (одна картинка)',
    video: 'Видео (Hanabi)',
    slideshow: 'Слайдшоу 15 сек + снап',
};

function runCli(args) {
    try {
        const proc = Gio.Subprocess.new([CLI, ...args], Gio.SubprocessFlags.NONE);
        proc.init(null);
        proc.wait_async(null, () => {});
    } catch (e) {
        console.error(`[rice-wallpaper] не удалось запустить ${CLI}: ${e.message}`);
    }
}

function readState() {
    try {
        const file = Gio.File.new_for_path(STATE_FILE);
        const [ok, bytes] = file.load_contents(null);
        if (!ok)
            return {};
        return JSON.parse(new TextDecoder().decode(bytes));
    } catch (_e) {
        return {};
    }
}

export default class RiceWallpaperEngine extends Extension {
    enable() {
        this._settings = this.getSettings();
        this._indicator = new PanelMenu.Button(0.0, 'Rice Wallpaper Engine', false);

        const icon = new St.Icon({
            icon_name: 'preferences-desktop-wallpaper-symbolic',
            style_class: 'system-status-icon',
        });
        this._indicator.add_child(icon);

        this._statusItem = new PopupMenu.PopupMenuItem('', {reactive: false});
        this._indicator.menu.addMenuItem(this._statusItem);
        this._indicator.menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());

        this._modeItems = {};
        for (const mode of ['static', 'video', 'slideshow']) {
            const item = new PopupMenu.PopupMenuItem(MODE_LABELS[mode]);
            item.connect('activate', () => {
                runCli(['set-mode', mode]);
                this._refreshSoon();
            });
            this._modeItems[mode] = item;
            this._indicator.menu.addMenuItem(item);
        }

        this._indicator.menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());

        this._soundItem = new PopupMenu.PopupMenuItem('');
        this._soundItem.connect('activate', () => {
            runCli(['sound', 'toggle']);
            this._refreshSoon();
        });
        this._indicator.menu.addMenuItem(this._soundItem);

        const nextItem = new PopupMenu.PopupMenuItem('Следующие обои (текущий режим)');
        nextItem.connect('activate', () => {
            runCli(['next']);
            this._refreshSoon();
        });
        this._indicator.menu.addMenuItem(nextItem);

        this._indicator.menu.connect('open-state-changed', (_menu, open) => {
            if (open)
                this._refresh();
        });

        Main.panel.addToStatusArea(this.uuid, this._indicator, 0, 'right');

        Main.wm.addKeybinding(
            'toggle-menu',
            this._settings,
            Meta.KeyBindingFlags.IGNORE_AUTOREPEAT,
            Shell.ActionMode.NORMAL | Shell.ActionMode.OVERVIEW,
            () => {
                if (this._indicator.menu.isOpen)
                    this._indicator.menu.close();
                else {
                    this._refresh();
                    this._indicator.menu.open();
                }
            }
        );
    }

    disable() {
        Main.wm.removeKeybinding('toggle-menu');
        this._settings = null;
        this._indicator.destroy();
        this._indicator = null;
    }

    _refreshSoon() {
        GLib.timeout_add(GLib.PRIORITY_DEFAULT, 700, () => {
            this._refresh();
            return GLib.SOURCE_REMOVE;
        });
    }

    _refresh() {
        const state = readState();
        const mode = state.mode ?? 'slideshow';
        const current = mode === 'video' ? state.video_file
            : mode === 'static' ? state.static_file : null;
        this._statusItem.label.text = `Режим: ${MODE_LABELS[mode] ?? mode}` +
            (current ? ` — ${current}` : '');
        for (const [m, item] of Object.entries(this._modeItems))
            item.setOrnament(m === mode
                ? PopupMenu.Ornament.CHECK : PopupMenu.Ornament.NONE);
        this._soundItem.label.text = state.video_muted === false
            ? 'Звук видео: ВКЛ (выключить)'
            : 'Звук видео: ВЫКЛ (включить)';
    }
}
