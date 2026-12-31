# ToastFish for Ubuntu 22.04.5 LTS

Native Linux port (Python 3 + GTK3). This is **not** Wine and does not try to
copy Windows 10 toast notifications. Recitation and the 4-choice quiz live in a
small always-on-top GTK window; the app stays in the tray.

The original Windows WPF app is unchanged.

## Install (22.04.5)

```bash
sudo apt-get update
sudo apt-get install -y \
  python3 \
  python3-gi \
  python3-gi-cairo \
  python3-openpyxl \
  gir1.2-gtk-3.0 \
  gir1.2-ayatanaappindicator3-0.1 \
  gir1.2-keybinder-3.0
```

`gir1.2-keybinder-3.0` is optional: it enables **X11** global hotkeys. The rest
of the app does not depend on it.

If you prefer pip for Excel support (and already have the GI packages):

```bash
python3 -m pip install -r linux/requirements.txt
```

## Run

From the repo root:

```bash
chmod +x linux/run.sh
./linux/run.sh
```

or:

```bash
PYTHONPATH=linux python3 -m toastfish
```

Headless check (no display required):

```bash
./linux/run.sh --self-test
PYTHONPATH=linux python3 -m unittest discover -s linux/tests -v
```

The tray icon is Ayatana AppIndicator / StatusNotifier. On GNOME, install an
AppIndicator extension if the icon does not appear (`gnome-shell-extension-appindicator`).

Progress is stored in `~/.local/share/toastfish/inami.db` (copied from
`Resources/inami.db` on first run). Session Excel logs go to
`~/.local/share/toastfish/Log/`. Custom-word template:
`Resources/自定义模板.xlsx`.

## What is cut on Linux

- English TTS (`System.Speech`)
- Japanese Goin MP3 playback (`Resources/Goin/*.mp3`)
- Autostart on login

Goin recitation still works; there is just no audio.

## Global hotkeys and Wayland

Ubuntu 22.04.5 GNOME 42 uses **Wayland by default**. Global key grabs are
unreliable there.

| Shortcut | Action |
| --- | --- |
| Alt+Q | Start recitation (current word book) |
| Alt+1 … Alt+4 | Recitation / quiz buttons 1–4 |
| Alt+` | Pronounce (no-op on Linux; TTS removed) |

- **X11:** the app tries `libkeybinder-3.0`. If the grab succeeds, shortcuts
  work even when another window is focused.
- **Wayland:** global grab is skipped. Focus the ToastFish overlay; the same
  keys work **without** Alt as well (`1`–`4`, `Q`, `` ` ``).
- Hotkeys never block the rest of the app. Use the tray menu or the overlay
  buttons if a grab fails.

`set_keep_above(True)` is best-effort. On Wayland the compositor may ignore
always-on-top; use the tray item **显示窗口** to focus the card.

## Tray menu

开始！, 导入单词, 英语词汇, 日语词汇, 随机测试, 单词个数, 英标类型, 自动日志, 重置进度, 退出.
