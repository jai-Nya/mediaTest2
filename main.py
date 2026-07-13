"""
Kivy Media Gallery — Android 13+ Media Permission Demo
=======================================================
Demonstrates Android runtime permission flow (legacy READ_EXTERNAL_STORAGE +
MANAGE_EXTERNAL_STORAGE for Android 11+), local media enumeration via
os.walk/pathlib, metadata extraction, and Pillow thumbnail generation.

Limitations (Kivy/buildozer on Android 13+):
- Only legacy READ_EXTERNAL_STORAGE / MANAGE_EXTERNAL_STORAGE available
- No granular READ_MEDIA_IMAGES / READ_MEDIA_VIDEO
- No native MediaStore / MediaMetadataRetriever — using os.walk + Pillow
- Scoped Storage (Android 10+) requires MANAGE_EXTERNAL_STORAGE (user must
  enable "Allow management of all files" in Settings)
"""

from __future__ import annotations

import os
import mimetypes
import threading
from datetime import datetime
from pathlib import Path
from functools import partial
from typing import Optional

from kivy.app import App
from kivy.clock import Clock
from kivy.lang import Builder
from kivy.metrics import dp, sp
from kivy.properties import (
    StringProperty, ListProperty, BooleanProperty, ObjectProperty, NumericProperty
)
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.recycleview import RecycleView
from kivy.uix.recycleview.views import RecycleDataViewBehavior
from kivy.uix.image import AsyncImage
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.popup import Popup
from kivy.uix.progressbar import ProgressBar
from kivy.uix.scrollview import ScrollView
from kivy.uix.gridlayout import GridLayout
from kivy.cache import Cache
from kivy.logger import Logger

# Android permission handling
try:
    from android.permissions import (
        request_permissions, check_permission, Permission
    )
    from android import api_version
    from jnius import autoclass
    ANDROID = True
    Environment = autoclass('android.os.Environment')
    Settings = autoclass('android.provider.Settings')
    Intent = autoclass('android.content.Intent')
    Uri = autoclass('android.net.Uri')
    PythonActivity = autoclass('org.kivy.android.PythonActivity')
except Exception:
    ANDROID = False
    api_version = 0

# Pillow for thumbnails
try:
    from PIL import Image
    PIL_AVAILABLE = True
except Exception:
    PIL_AVAILABLE = False
    Logger.warning("Pillow not available; thumbnails disabled")

# ─── Constants ──────────────────────────────────────────────────────────────
THUMB_SIZE = (160, 160)
THUMB_DIR = Path(__file__).parent / "thumbnails"
MEDIA_ROOTS = [
    Path("/storage/emulated/0/DCIM"),
    Path("/storage/emulated/0/Pictures"),
    Path("/storage/emulated/0/Movies"),
    Path("/storage/emulated/0/Download"),
    Path("/storage/emulated/0/DCIM/Camera"),
]
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif", ".heic"}
VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".webm", ".3gp", ".avi"}
MEDIA_EXTS = IMAGE_EXTS | VIDEO_EXTS

Cache.register("thumbnails", limit=200, timeout=300)

# ─── KV UI ──────────────────────────────────────────────────────────────────
KV = """
<MediaItem@RecycleDataViewBehavior+BoxLayout>:
    orientation: 'vertical'
    size_hint_y: None
    height: dp(220)
    padding: dp(8)
    spacing: dp(4)
    index: 0
    path: ''
    media_type: 'unknown'

    AsyncImage:
        id: thumb
        size_hint_y: None
        height: dp(160)
        allow_stretch: True
        keep_ratio: True
        source: root.thumb_source if root.thumb_source else ''

    Label:
        id: name_lbl
        size_hint_y: None
        height: dp(20)
        text_size: self.width, None
        halign: 'left'
        valign: 'middle'
        font_size: sp(12)
        text: root.filename

    Label:
        id: meta_lbl
        size_hint_y: None
        height: dp(18)
        text_size: self.width, None
        halign: 'left'
        valign: 'middle'
        font_size: sp(10)
        color: 0.6, 0.6, 0.6, 1
        text: root.meta_text

    Button:
        size_hint_y: None
        height: dp(32)
        font_size: sp(11)
        text: 'Open' if root.can_open else 'No viewer'
        on_release: root.open_file() if root.can_open else None
        disabled: not root.can_open

<PermissionPopup@Popup>:
    title: 'Permission Required'
    size_hint: 0.9, 0.5
    auto_dismiss: False
    BoxLayout:
        orientation: 'vertical'
        padding: dp(16)
        spacing: dp(12)
        Label:
            text: root.message
            text_size: self.width, None
            halign: 'center'
            valign: 'middle'
        ProgressBar:
            id: pb
            max: 100
            value: 0
            size_hint_y: None
            height: dp(20)
        BoxLayout:
            size_hint_y: None
            height: dp(48)
            spacing: dp(8)
            Button:
                text: 'Open Settings'
                on_release: root.open_settings()
            Button:
                text: 'Retry'
                on_release: root.retry()

<MediaGallery>:
    orientation: 'vertical'
    spacing: dp(8)
    padding: dp(8)

    BoxLayout:
        size_hint_y: None
        height: dp(48)
        spacing: dp(8)
        Label:
            text: 'Media Gallery (Android 13+ Demo)'
            font_size: sp(16)
            bold: True
            halign: 'left'
            text_size: self.width, None
        Button:
            text: 'Refresh'
            size_hint_x: None
            width: dp(100)
            on_release: root.start_scan()
        Button:
            text: 'Permissions'
            size_hint_x: None
            width: dp(100)
            on_release: root.check_permissions()

    BoxLayout:
        size_hint_y: None
        height: dp(28)
        Label:
            id: status_lbl
            text: 'Status: Checking permissions...'
            font_size: sp(11)
            halign: 'left'
            text_size: self.width, None
            color: 0.7, 0.7, 0.7, 1

    ProgressBar:
        id: progress
        max: 100
        value: 0
        size_hint_y: None
        height: dp(4)
        opacity: 0

    RecycleView:
        id: rv
        viewclass: 'MediaItem'
        scroll_type: ['bars', 'content']
        scroll_wheel_distance: dp(114)
        bar_width: dp(6)
        RecycleGridLayout:
            id: grid
            cols: 2
            spacing: dp(8)
            padding: dp(4)
            default_size: None, dp(220)
            default_size_hint: 0.5, None
            size_hint_y: None
            height: self.minimum_height
            orientation: 'vertical'
"""

Builder.load_string(KV)

# ─── Helpers ────────────────────────────────────────────────────────────────

def get_media_roots() -> list[Path]:
    """Return media directories to scan. On Android, use Environment paths."""
    if ANDROID:
        try:
            roots = [
                Path(Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DCIM).getAbsolutePath()),
                Path(Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_PICTURES).getAbsolutePath()),
                Path(Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_MOVIES).getAbsolutePath()),
                Path(Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOWNLOADS).getAbsolutePath()),
            ]
            # Add Camera subdir if exists
            cam = roots[0] / "Camera"
            if cam.exists():
                roots.append(cam)
            return [r for r in roots if r.exists()]
        except Exception as e:
            Logger.warning(f"MediaGallery: Failed to get Android env dirs: {e}")
    return [r for r in MEDIA_ROOTS if r.exists()]


def is_media_file(path: Path) -> bool:
    return path.suffix.lower() in MEDIA_EXTS


def get_media_type(path: Path) -> str:
    ext = path.suffix.lower()
    if ext in IMAGE_EXTS:
        return "image"
    if ext in VIDEO_EXTS:
        return "video"
    return "unknown"


def format_size(size: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024:
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} TB"


def format_mtime(ts: float) -> str:
    return datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M")


def make_thumb(path: Path) -> Optional[str]:
    """Generate or retrieve cached thumbnail. Returns local file path or None."""
    if not PIL_AVAILABLE:
        return None
    if path.suffix.lower() in VIDEO_EXTS:
        # Video thumbnails not supported without ffmpeg; return None
        return None

    THUMB_DIR.mkdir(parents=True, exist_ok=True)
    thumb_name = f"{path.stem}_{path.stat().st_size}_{int(path.stat().st_mtime)}.jpg"
    thumb_path = THUMB_DIR / thumb_name

    if thumb_path.exists():
        return str(thumb_path)

    try:
        with Image.open(path) as im:
            im.thumbnail(THUMB_SIZE, Image.Resampling.LANCZOS)
            if im.mode in ("RGBA", "P"):
                im = im.convert("RGB")
            im.save(thumb_path, "JPEG", quality=75)
        Cache.append("thumbnails", str(path), str(thumb_path))
        return str(thumb_path)
    except Exception as e:
        Logger.warning(f"MediaGallery: Thumbnail failed for {path}: {e}")
        return None


def scan_media(progress_cb=None) -> list[dict]:
    """Scan media roots and return list of media info dicts."""
    results = []
    total_files = 0
    scanned = 0

    # First pass: count
    for root in get_media_roots():
        for _ in root.rglob("*"):
            total_files += 1

    if total_files == 0:
        return results

    for root in get_media_roots():
        for path in root.rglob("*"):
            scanned += 1
            if progress_cb:
                progress_cb(int(scanned / total_files * 100))
            if not path.is_file() or not is_media_file(path):
                continue
            try:
                stat = path.stat()
                mime, _ = mimetypes.guess_type(str(path))
                media_type = get_media_type(path)
                thumb = make_thumb(path) if media_type == "image" else None
                results.append({
                    "path": str(path),
                    "filename": path.name,
                    "size": stat.st_size,
                    "mtime": stat.st_mtime,
                    "mime": mime or "unknown",
                    "media_type": media_type,
                    "thumb": thumb,
                    "can_open": media_type == "image" and ANDROID,  # videos need intent chooser
                })
            except (OSError, PermissionError):
                continue
    return results


# ─── UI Widgets ─────────────────────────────────────────────────────────────
class MediaItem(BoxLayout):
    index = NumericProperty(0)
    path = StringProperty("")
    filename = StringProperty("")
    media_type = StringProperty("unknown")
    thumb_source = StringProperty("")
    meta_text = StringProperty("")
    can_open = BooleanProperty(False)

    def refresh_view_attrs(self, rv, index, data):
        self.index = index
        self.path = data.get("path", "")
        self.filename = data.get("filename", "")
        self.media_type = data.get("media_type", "unknown")
        self.thumb_source = data.get("thumb") or ""
        size = format_size(data.get("size", 0))
        mtime = format_mtime(data.get("mtime", 0))
        mime = data.get("mime", "unknown")
        self.meta_text = f"{data['media_type'].title()} • {size} • {mime} • {mtime}"
        self.can_open = data.get("can_open", False)
        return super().refresh_view_attrs(rv, index, data)

    def open_file(self):
        if not ANDROID or not self.path:
            return
        try:
            uri = Uri.parse(f"file://{self.path}")
            intent = Intent(Intent.ACTION_VIEW)
            intent.setDataAndType(uri, self.media_type + "/*")
            intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            PythonActivity.mActivity.startActivity(intent)
        except Exception as e:
            Logger.error(f"MediaGallery: Failed to open {self.path}: {e}")


class PermissionPopup(Popup):
    message = StringProperty("")
    callback = ObjectProperty(None)

    def open_settings(self):
        if ANDROID:
            intent = Intent(Settings.ACTION_MANAGE_APP_ALL_FILES_ACCESS_PERMISSION)
            uri = Uri.parse(f"package:{PythonActivity.mActivity.getPackageName()}")
            intent.setData(uri)
            PythonActivity.mActivity.startActivity(intent)
        self.dismiss()

    def retry(self):
        self.dismiss()
        if self.callback:
            self.callback()


class MediaGallery(BoxLayout):
    status_text = StringProperty("Status: Checking permissions...")

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._scan_thread = None
        self._popup = None
        Clock.schedule_once(lambda dt: self.check_permissions(), 0.5)

    # ─── Permission Flow ──────────────────────────────────────────────────
    def check_permissions(self):
        if not ANDROID:
            self.status_text = "Status: Running on desktop (no Android permissions)"
            self.start_scan()
            return

        api = api_version
        self.status_text = f"Status: Android API {api} — checking permissions..."

        if api >= 33:  # Android 13+
            # Granular media permissions NOT exposed in python-for-android
            # Fall back to MANAGE_EXTERNAL_STORAGE check
            self._request_manage_storage()
        elif api >= 30:  # Android 11+
            self._request_manage_storage()
        else:  # Android 10 and below
            self._request_legacy_storage()

    def _request_legacy_storage(self):
        perm = Permission.READ_EXTERNAL_STORAGE
        if check_permission(perm):
            self.status_text = "Status: READ_EXTERNAL_STORAGE granted"
            self.start_scan()
        else:
            self.status_text = "Status: Requesting READ_EXTERNAL_STORAGE..."
            request_permissions([perm], self._on_permission_result)

    def _request_manage_storage(self):
        if not ANDROID:
            self.start_scan()
            return
        try:
            # Check MANAGE_EXTERNAL_STORAGE via Settings API
            activity = PythonActivity.mActivity
            env = activity.getSystemService(activity.ENVIRONMENT_SERVICE)
            # Python-for-android doesn't expose isExternalStorageManager directly,
            # so we try to list a restricted dir as a proxy
            test_dir = Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DCIM)
            try:
                test_dir.list()
                self.status_text = "Status: MANAGE_EXTERNAL_STORAGE granted"
                self.start_scan()
            except Exception:
                self._show_manage_storage_popup()
        except Exception as e:
            Logger.error(f"MediaGallery: Permission check failed: {e}")
            self._show_manage_storage_popup()

    def _show_manage_storage_popup(self):
        self.status_text = "Status: MANAGE_EXTERNAL_STORAGE required (Android 11+)"
        msg = (
            "Android 11+ requires 'Allow management of all files' permission.\n\n"
            "Tap 'Open Settings' → enable 'Allow management of all files' for this app → return and tap 'Retry'."
        )
        self._popup = PermissionPopup(message=msg, callback=self.check_permissions)
        self._popup.open()

    def _on_permission_result(self, permissions, grants):
        if all(grants):
            self.status_text = "Status: Permission granted"
            self.start_scan()
        else:
            self.status_text = "Status: Permission denied"
            self._show_permission_denied()

    def _show_permission_denied(self):
        msg = "Storage permission denied. Enable in Settings → Apps → This App → Permissions."
        self._popup = PermissionPopup(message=msg, callback=self.check_permissions)
        self._popup.open()

    # ─── Scanning ─────────────────────────────────────────────────────────
    def start_scan(self):
        self.ids.progress.value = 0
        self.ids.progress.opacity = 1
        self.status_text = "Status: Scanning media files..."
        self._scan_thread = threading.Thread(target=self._scan_worker, daemon=True)
        self._scan_thread.start()

    def _scan_worker(self):
        def progress(pct):
            Clock.schedule_once(lambda dt: setattr(self.ids.progress, "value", pct))

        try:
            items = scan_media(progress_cb=progress)
            Clock.schedule_once(lambda dt: self._on_scan_done(items), 0)
        except Exception as e:
            Logger.error(f"MediaGallery: Scan failed: {e}")
            Clock.schedule_once(lambda dt: self._on_scan_done([]), 0)

    def _on_scan_done(self, items: list[dict]):
        self.ids.progress.opacity = 0
        self.ids.grid.data = items
        self.status_text = f"Status: Found {len(items)} media file(s)"

    # ─── Kivy Lifecycle ──────────────────────────────────────────────────
    def on_stop(self):
        if self._scan_thread and self._scan_thread.is_alive():
            # Thread is daemon; will exit on app close
            pass


class MediaGalleryApp(App):
    title = "Media Gallery (Android 13+ Demo)"

    def build(self):
        return MediaGallery()

    def on_pause(self):
        return True

    def on_resume(self):
        self.root.check_permissions()


if __name__ == "__main__":
    MediaGalleryApp().run()