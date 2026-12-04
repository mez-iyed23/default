import 'dart:convert';

import 'package:shared_preferences/shared_preferences.dart';

import '../models/auth_session.dart';
import 'app_config.dart';

/// Persistance locale du jeton, du profil et de l'adresse du serveur.
class SessionStore {
  SessionStore._(this._prefs);

  static const String _baseUrlKey = 'base_url';
  static const String _sessionKey = 'auth_session';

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

  AuthSession? readSession() {
    final raw = _prefs.getString(_sessionKey);
    if (raw == null || raw.isEmpty) {
      return null;
    }
    try {
      final decoded = jsonDecode(raw);
      if (decoded is Map) {
        final map = decoded.map((key, value) => MapEntry(key.toString(), value));
        final session = AuthSession.fromJson(map);
        return session.token.isEmpty ? null : session;
      }
    } catch (_) {
      // Stockage corrompu : on repart d'une session vierge.
    }
    return null;
  }

  Future<void> saveSession(AuthSession session) =>
      _prefs.setString(_sessionKey, jsonEncode(session.toJson()));

  Future<void> clearSession() => _prefs.remove(_sessionKey);
}
