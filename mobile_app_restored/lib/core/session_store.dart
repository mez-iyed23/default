import 'dart:convert';

import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../models/mobile_session.dart';
import 'app_config.dart';

/// Persistance locale du jeton, du profil, de l'adresse du serveur et du thème.
class SessionStore {
  SessionStore._(this._prefs);

  static const String _baseUrlKey = 'base_url';
  static const String _sessionKey = 'mobile_session';
  static const String _themeKey = 'theme_mode';
  static const String _localeKey = 'locale';

  final SharedPreferences _prefs;

  static Future<SessionStore> load() async {
    final prefs = await SharedPreferences.getInstance();
    return SessionStore._(prefs);
  }

  String get baseUrl {
    final stored = _prefs.getString(_baseUrlKey);
    if (stored == null || stored.isEmpty) {
      return AppConfig.defaultBaseUrl;
    }
    return stored;
  }

  Future<void> setBaseUrl(String value) =>
      _prefs.setString(_baseUrlKey, AppConfig.normalizeBaseUrl(value));

  ThemeMode get themeMode {
    switch (_prefs.getString(_themeKey)) {
      case 'light':
        return ThemeMode.light;
      case 'dark':
        return ThemeMode.dark;
      default:
        return ThemeMode.system;
    }
  }

  Future<void> setThemeMode(ThemeMode mode) =>
      _prefs.setString(_themeKey, mode.name);

  Locale get locale {
    switch (_prefs.getString(_localeKey)) {
      case 'fr':
        return const Locale('fr');
      case 'ar':
        return const Locale('ar');
      default:
        return const Locale('en');
    }
  }

  Future<void> setLocale(Locale locale) =>
      _prefs.setString(_localeKey, locale.languageCode);

  MobileSession? readSession() {
    final raw = _prefs.getString(_sessionKey);
    if (raw == null || raw.isEmpty) {
      return null;
    }
    try {
      final decoded = jsonDecode(raw);
      if (decoded is Map) {
        final map =
            decoded.map((key, value) => MapEntry(key.toString(), value));
        final session = MobileSession.fromJson(map);
        return session.token.isEmpty ? null : session;
      }
    } catch (_) {
      // Stockage corrompu : on repart d'une session vierge.
    }
    return null;
  }

  Future<void> saveSession(MobileSession session) =>
      _prefs.setString(_sessionKey, jsonEncode(session.toJson()));

  Future<void> clearSession() => _prefs.remove(_sessionKey);

  Future<String?> readTimetableCache() async =>
      _prefs.getString('timetable_cache');

  Future<void> saveTimetableCache(String value) =>
      _prefs.setString('timetable_cache', value);
}
