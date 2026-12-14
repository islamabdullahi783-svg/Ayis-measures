[app]
title = AYIS Net Strength
package.name = ayisnet
package.domain = org.ayis
source.dir = .
source.include_exts = py,png,jpg,kv,atlas
source.exclude_dirs = .github,bin,.buildozer
version = 1.0
requirements = python3==3.11.5,hostpython3==3.11.5,kivy==2.3.0,certifi,openssl
orientation = portrait
fullscreen = 0
android.api = 33
android.minapi = 24
android.ndk = 25b
android.archs = arm64-v8a
android.permissions = INTERNET
android.accept_sdk_license = True
p4a.branch = v2024.01.21

[buildozer]
log_level = 2
warn_on_root = 1
