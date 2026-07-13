[app]

# (str) Title of your application
title = Media Gallery Demo

# (str) Package name
package.name = mediagallerydemo

# (str) Package domain (needs domain.reverse.notation)
package.domain = org.example

# (str) Source code where the main.py live
source.dir = .

# (list) Source files to include
source.include_exts = py,png,jpg,kv,atlas,json,txt

# (list) Application requirements
# comma separated e.g. requirements = sqlite3,kivy
requirements = python3,kivy,pillow,android,jnius

# (int) Target Android API level (Android 13 = 33)
android.api = 33

# (int) Minimum Android API level (Android 8.0 = 26)
android.minapi = 26

# (int) Android SDK version to use
android.sdk = 33

# (str) Android NDK version to use
android.ndk = 25c

# (bool) Request MANAGE_EXTERNAL_STORAGE permission (Android 11+)
# This is NOT exposed in python-for-android by default.
# We request READ_EXTERNAL_STORAGE and guide user to enable MANAGE_EXTERNAL_STORAGE manually.
android.permissions = READ_EXTERNAL_STORAGE,WRITE_EXTERNAL_STORAGE,MANAGE_EXTERNAL_STORAGE

# (list) Permissions to request at runtime (handled manually in code)
# android.permissions = READ_EXTERNAL_STORAGE, WRITE_EXTERNAL_STORAGE

# (int) Android target SDK version
android.target = 33

# (str) Android entry point (default is 'main')
# android.entrypoint = main

# (list) Extra Java/Jar files to include
android.extra_java_libs =

# (list) Extra AAR files to include
android.extra_aar =

# (list) Extra Gradle dependencies
android.gradle_dependencies =

# (str) Orientation: portrait, landscape, sensor, user
orientation = portrait

# (bool) Allow backup
android.allow_backup = False

# (str) Version code (integer)
version.code = 1

# (str) Version name
version.name = 1.0.0

# (bool) If true, skip compiling .py to .pyc
compile_pyo = False

[buildozer]

# (int) Log level (2 = info, 1 = debug)
log_level = 2

# (bool) Warn on root
warn_on_root = 1

# (str) Build directory
build_dir = .buildozer

# (str) Distribution directory
bin_dir = ./bin

[app:buildozer]
# (int) Number of parallel jobs for build
jobs = 4