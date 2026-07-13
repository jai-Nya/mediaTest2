# Kivy Media Gallery — Android 13+ Permission Demo

> ⚠️ **Important Limitations** — This uses Kivy + buildozer which does **not** expose Android 13's granular media permissions (`READ_MEDIA_IMAGES`, `READ_MEDIA_VIDEO`) or native `MediaStore`/`MediaMetadataRetriever` APIs. You will learn Kivy + buildozer workflow, but **not Android's actual modern permission system**.

## What This App Does

1. **Permission Flow**: Requests `READ_EXTERNAL_STORAGE` (Android ≤10) or guides user to enable `MANAGE_EXTERNAL_STORAGE` (Android 11+) via Settings
2. **Scans Media**: Walks common media directories (`DCIM`, `Pictures`, `Movies`, `Download`)
3. **Shows Metadata**: Filename, path, size, MIME type, last modified date
4. **Thumbnails**: Generates JPEG thumbnails for images using Pillow (cached)
5. **Open Files**: Launches system intent for images (video needs file manager)

## Project Structure

```
kivy_media_app/
├── main.py              # Kivy app (permission + scan + UI)
├── buildozer.spec       # Buildozer config (API 33, permissions)
└── thumbnails/          # Generated thumbnails (created at runtime)
```

## Build Options (Windows)

Since buildozer requires Linux, you have two paths:

### Option A: WSL2 (Ubuntu on Windows) — Recommended

```bash
# 1. Enable WSL2 (PowerShell as Admin)
wsl --install -d Ubuntu

# 2. Restart Windows, then open Ubuntu from Start menu
# 3. Inside Ubuntu:
sudo apt update && sudo apt install -y \
  git zip unzip openjdk-17-jdk python3-pip python3-venv \
  autoconf libtool pkg-config cmake libffi-dev libssl-dev \
  build-essential ccache

# 4. Install buildozer
pip install --user --upgrade pip setuptools
pip install --user buildozer cython

# 5. Copy project to WSL filesystem (NOT /mnt/c — use ~/projects)
mkdir -p ~/projects
cp -r /mnt/c/Users/Jair/kivy_media_app ~/projects/
cd ~/projects/kivy_media_app

# 6. Build debug APK
buildozer -v android debug

# 7. APK location: ./bin/mediagallerydemo-1.0.0-armeabi-v7a-debug.apk
#    Copy to Windows: cp bin/*.apk /mnt/c/Users/Jair/
```

### Option B: GitHub Actions — No Local Setup

1. Push this folder to a GitHub repo
2. Enable Actions in repo settings
3. Create `.github/workflows/build.yml`:

```yaml
name: Build APK
on:
  push:
    branches: [main]
  workflow_dispatch:

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Setup buildozer
        run: |
          sudo apt update && sudo apt install -y \
            git zip unzip openjdk-17-jdk python3-pip python3-venv \
            autoconf libtool pkg-config cmake libffi-dev libssl-dev \
            build-essential ccache
          pip install --user buildozer cython
      - name: Build
        run: buildozer -v android debug
      - name: Upload APK
        uses: actions/upload-artifact@v4
        with:
          name: apk
          path: bin/*.apk
```

4. Push → Actions tab → wait ~15 min → download APK artifact

## Install on Device

```bash
# Via ADB (USB debugging enabled)
adb install -r mediagallerydemo-1.0.0-armeabi-v7a-debug.apk

# Or transfer APK to phone and tap to install
```

## First Run (Android 11+)

1. App opens → "MANAGE_EXTERNAL_STORAGE required"
2. Tap **Open Settings** → enable **Allow management of all files** for "Media Gallery Demo"
3. Return to app → tap **Retry**
4. App scans and displays media grid
5. Tap **Open** on any image to view in system viewer

## Android Version Behavior

| Android Version | Permission Requested | User Action |
|-----------------|---------------------|-------------|
| ≤10 (API ≤29) | `READ_EXTERNAL_STORAGE` | Standard runtime dialog |
| 11-12 (API 30-31) | `MANAGE_EXTERNAL_STORAGE` | Settings screen → toggle |
| 13+ (API 33+) | `MANAGE_EXTERNAL_STORAGE` | Same as 11/12 (granular perms NOT available in Kivy) |

## Known Issues

- **Video thumbnails**: Not supported (needs ffmpeg/PyAV — too heavy for buildozer)
- **HEIC images**: Pillow may not decode; shows placeholder
- **Scoped Storage**: App can only read media it created unless MANAGE_EXTERNAL_STORAGE granted
- **Performance**: First scan is slow on large libraries; subsequent runs use thumbnail cache

## Learning Next Steps

To learn **real Android media permissions** (`READ_MEDIA_IMAGES/VIDEO`, `MediaStore`, `MediaMetadataRetriever`):
- Use **Chaquopy** (Python inside Android Studio Gradle project)
- Or write Kotlin/Java directly

This Kivy project teaches: Kivy UI, buildozer, Android permission concepts, threading, Pillow, file I/O — but not the modern Android media API surface.