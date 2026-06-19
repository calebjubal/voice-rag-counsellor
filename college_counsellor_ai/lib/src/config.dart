import 'package:flutter/foundation.dart';

/// App configuration.
class AppConfig {
  /// Base URL of the development token server (src/token_server.py).
  ///
  /// Override at build/run time with:
  ///   flutter run --dart-define=TOKEN_SERVER_URL=http://192.168.1.50:8080
  ///
  /// Defaults are platform-aware: the Android emulator reaches the host
  /// machine via 10.0.2.2, while web/desktop/iOS-simulator use localhost.
  static String get tokenServerUrl {
    const override = String.fromEnvironment('TOKEN_SERVER_URL');
    if (override.isNotEmpty) return override;
    if (!kIsWeb && defaultTargetPlatform == TargetPlatform.android) {
      return 'http://10.0.2.2:8080';
    }
    return 'http://localhost:8080';
  }

  static const String universityName = 'Meridian University';
  static const String counsellorName = 'Ava';
}
