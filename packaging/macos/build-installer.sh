#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
REPOSITORY_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
PYTHON_BIN="${PYTHON_BIN:-python3}"
VERSION="${1:-${AUTOCONNECT_VERSION:-}}"

cd "$REPOSITORY_ROOT"
if [[ -z "$VERSION" ]]; then
    VERSION="$($PYTHON_BIN -c 'import wifi_agent; print(wifi_agent.APP_VERSION)')"
fi

BUILD_ROOT="$REPOSITORY_ROOT/build/macos"
ASSET_DIRECTORY="$BUILD_ROOT/assets"
OUTPUT_DIRECTORY="$BUILD_ROOT/installer"
APP_PATH="$BUILD_ROOT/dist/AutoConnect.app"
ARCHITECTURE="$(uname -m)"
ARTIFACT_STEM="AutoConnect-$VERSION-macOS-$ARCHITECTURE"

rm -rf "$BUILD_ROOT"
mkdir -p "$ASSET_DIRECTORY" "$OUTPUT_DIRECTORY"

"$PYTHON_BIN" packaging/generate_assets.py --version "$VERSION" --output-dir "$ASSET_DIRECTORY"

EXCLUDED_MODULES=(
    unittest pydoc doctest pdb bdb difflib
    sqlite3 xmlrpc turtle turtledemo lib2to3
    ensurepip venv idlelib curses multiprocessing
    asyncio ftplib imaplib poplib smtplib nntplib
    telnetlib cgi cgitb mailbox tarfile decimal
    fractions statistics cProfile profile pstats
    timeit trace test tkinter.test tkinter.tix
    setuptools pkg_resources pip wheel distutils
    keyring.backends.SecretService keyring.backends.kwallet
    keyring.backends.Windows keyring.backends.chainer
    keyring.backends.libsecret
    PIL.ImageTk PIL.ImageQt PIL.ImageShow PIL.ImageEnhance
    PIL.ImageFilter PIL.ImageChops PIL.ImageCms
    PIL.WebPImagePlugin PIL.TiffImagePlugin PIL.PdfImagePlugin
    PIL.EpsImagePlugin PIL.JpegImagePlugin PIL.Jpeg2KImagePlugin
    PIL.PsdImagePlugin PIL.AvifImagePlugin PIL.GifImagePlugin
    PIL.IcoImagePlugin PIL.ImImagePlugin PIL.PcxImagePlugin
    PIL.SgiImagePlugin PIL.TgaImagePlugin PIL.XbmImagePlugin
    PIL.XpmImagePlugin PIL.FpxImagePlugin PIL.GbrImagePlugin
    PIL.MpegImagePlugin PIL.MspImagePlugin PIL.PalmImagePlugin
    PIL.PcdImagePlugin PIL.PixarImagePlugin PIL.SunImagePlugin
    PIL.WalImagePlugin PIL.WmfImagePlugin PIL.FliImagePlugin
    PIL.MicImagePlugin PIL.IptcImagePlugin PIL.BufrStubImagePlugin
    PIL.FitsImagePlugin PIL.GribStubImagePlugin PIL.Hdf5StubImagePlugin
    PIL.McIdasImagePlugin PIL.QoiImagePlugin PIL.SpiderImagePlugin
    PIL.BlpImagePlugin PIL.DdsImagePlugin PIL.DcxImagePlugin
    PIL.FtexImagePlugin PIL.MpoImagePlugin
)

PYINSTALLER_ARGUMENTS=(
    --noconfirm
    --clean
    --windowed
    --onedir
    --name "AutoConnect"
    --icon "$ASSET_DIRECTORY/autoconnect.icns"
    --osx-bundle-identifier "com.vaibhcodes.autoconnect"
    --target-architecture "$ARCHITECTURE"
    --paths "$REPOSITORY_ROOT"
    --paths "$ASSET_DIRECTORY"
    --collect-submodules autoconnect
    --hidden-import keyring.backends.macOS
    --hidden-import keyring.backends.macOS.api
    --hidden-import pystray._darwin
    --distpath "$BUILD_ROOT/dist"
    --workpath "$BUILD_ROOT/work"
    --specpath "$BUILD_ROOT/spec"
)
for mod in "${EXCLUDED_MODULES[@]}"; do
    PYINSTALLER_ARGUMENTS+=(--exclude-module "$mod")
done
if [[ -f "$REPOSITORY_ROOT/assets/icons/autoconnect.icns" ]]; then
    PYINSTALLER_ARGUMENTS+=(--add-data "$REPOSITORY_ROOT/assets/icons/autoconnect.icns:assets/icons")
fi
if [[ -n "${MACOS_APP_SIGNING_IDENTITY:-}" ]]; then
    PYINSTALLER_ARGUMENTS+=(--codesign-identity "$MACOS_APP_SIGNING_IDENTITY")
fi
"$PYTHON_BIN" -m PyInstaller "${PYINSTALLER_ARGUMENTS[@]}" wifi_agent.py

# Prune unused Tcl/Tk demos, timezone data, tix, and message catalogs before signing/self-test.
find "$APP_PATH/Contents" -type d \( -name "tzdata" -o -name "demos" -o -name "tix*" -o -name "msgs" \) -path "*tcl*" -prune -exec rm -rf {} + 2>/dev/null || true
find "$APP_PATH/Contents" -type d \( -name "demos" -o -name "tix*" \) -path "*tk*" -prune -exec rm -rf {} + 2>/dev/null || true
du -sh "$APP_PATH" || true

/usr/libexec/PlistBuddy -c "Add :CFBundleShortVersionString string $VERSION" "$APP_PATH/Contents/Info.plist" 2>/dev/null \
    || /usr/libexec/PlistBuddy -c "Set :CFBundleShortVersionString $VERSION" "$APP_PATH/Contents/Info.plist"
/usr/libexec/PlistBuddy -c "Add :CFBundleVersion string $VERSION" "$APP_PATH/Contents/Info.plist" 2>/dev/null \
    || /usr/libexec/PlistBuddy -c "Set :CFBundleVersion $VERSION" "$APP_PATH/Contents/Info.plist"

if [[ -n "${MACOS_APP_SIGNING_IDENTITY:-}" ]]; then
    codesign --force --options runtime --timestamp --sign "$MACOS_APP_SIGNING_IDENTITY" "$APP_PATH"
else
    codesign --force --options runtime --sign - "$APP_PATH"
fi
codesign --verify --deep --strict --verbose=2 "$APP_PATH"

# Catch the most common "installs but will not open" failures before an
# installer is published: invalid final signing, missing Tcl/Tk, tray backend,
# vault, or image modules.
APP_EXECUTABLE="$APP_PATH/Contents/MacOS/AutoConnect"
if ! "$APP_EXECUTABLE" self-test; then
    echo "The packaged macOS application failed its startup self-test." >&2
    exit 1
fi

PACKAGE_PATH="$OUTPUT_DIRECTORY/$ARTIFACT_STEM.pkg"
PACKAGE_PAYLOAD="$BUILD_ROOT/package-payload"
COMPONENT_PACKAGE="$BUILD_ROOT/AutoConnect-component.pkg"
mkdir -p "$PACKAGE_PAYLOAD/Applications"
ditto "$APP_PATH" "$PACKAGE_PAYLOAD/Applications/AutoConnect.app"
pkgbuild \
    --root "$PACKAGE_PAYLOAD" \
    --identifier "com.vaibhcodes.autoconnect" \
    --version "$VERSION" \
    --install-location / \
    --scripts "$SCRIPT_DIR/scripts" \
    "$COMPONENT_PACKAGE"

PRODUCTBUILD_ARGUMENTS=(--package "$COMPONENT_PACKAGE")
if [[ -n "${MACOS_INSTALLER_SIGNING_IDENTITY:-}" ]]; then
    PRODUCTBUILD_ARGUMENTS+=(--sign "$MACOS_INSTALLER_SIGNING_IDENTITY")
fi
productbuild "${PRODUCTBUILD_ARGUMENTS[@]}" "$PACKAGE_PATH"

DMG_STAGE="$BUILD_ROOT/dmg"
mkdir -p "$DMG_STAGE"
ditto "$APP_PATH" "$DMG_STAGE/AutoConnect.app"
ln -s /Applications "$DMG_STAGE/Applications"
DMG_PATH="$OUTPUT_DIRECTORY/$ARTIFACT_STEM.dmg"
hdiutil create -volname "AutoConnect" -srcfolder "$DMG_STAGE" -ov -format UDZO -imagekey zlib-level=9 "$DMG_PATH"
if [[ -n "${MACOS_APP_SIGNING_IDENTITY:-}" ]]; then
    codesign --force --timestamp --sign "$MACOS_APP_SIGNING_IDENTITY" "$DMG_PATH"
fi

if [[ -n "${APPLE_NOTARY_KEYCHAIN_PROFILE:-}" ]]; then
    for artifact in "$PACKAGE_PATH" "$DMG_PATH"; do
        xcrun notarytool submit "$artifact" --keychain-profile "$APPLE_NOTARY_KEYCHAIN_PROFILE" --wait
        xcrun stapler staple "$artifact"
    done
fi

echo "macOS installers created in $OUTPUT_DIRECTORY"
