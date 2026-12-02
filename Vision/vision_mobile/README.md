# Vision AI Mobile Client

This Flutter project is an experimental Android client for the separate
Vision shared API. It is not the Windows desktop dashboard and does not
provide a backend by itself.

## Requirements

- Flutter and Dart versions allowed by `pubspec.yaml` (`>=3.3.0 <4.0.0`).
- Android Studio with an Android SDK/emulator, or a connected Android device.
- A running instance of `Vision/vision_backend/`.

## Run on an Android emulator

From this directory:

```powershell
flutter pub get
flutter run
```

The default API URL `http://10.0.2.2:8000` is the Android emulator's route to
the host computer. Run the backend on port `8000` and configure its provider
keys before starting the app.

For a physical device or a different API host, provide the base URL at build
time:

```powershell
flutter run --dart-define=VISION_API_URL=http://YOUR_HOST_ADDRESS:8000
```

The device and server must be on a network that permits the connection. Do not
expose an unauthenticated development server to the public internet.

## Validate

```powershell
flutter analyze
```

The Android project files are under `android/`. Do not commit generated
Gradle/Flutter output, local SDK paths, signing keys, or release credentials.
