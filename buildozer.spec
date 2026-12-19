[app]
title = Comparateur CSV
package.name = csvdiff
package.domain = org.csvdiff
source.dir = app_src
source.include_exts = py,png,jpg,kv,atlas
icon.filename = app_src/icon.png
version = 0.1
requirements = python3,kivy
orientation = all
fullscreen = 0

android.api = 35
android.minapi = 24
android.archs = arm64-v8a, armeabi-v7a
p4a.branch = release-2024.01.21
android.sdk_path = /usr/local/lib/android/sdk
android.ndk_path = /usr/local/lib/android/sdk/ndk/28.2.13676358
android.permissions = READ_EXTERNAL_STORAGE,WRITE_EXTERNAL_STORAGE,MANAGE_EXTERNAL_STORAGE
android.allow_backup = True
android.accept_sdk_license = True

[buildozer]
log_level = 2
warn_on_root = 1
