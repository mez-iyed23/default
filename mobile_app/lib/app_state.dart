import 'package:flutter/foundation.dart';

import 'core/api_client.dart';
import 'core/app_config.dart';
import 'core/session_store.dart';
import 'models/auth_session.dart';
import 'services/notification_service.dart';

/// État applicatif : session, client HTTP et compteur de notifications.
class AppState extends ChangeNotifier {
  AppState(this.store) : _api = ApiClient(baseUrl: store.baseUrl) {
    _session = store.readSession();
    _api.token = _session?.token;
  }

  final SessionStore store;
  final ApiClient _api;

  AuthSession? _session;
  int _unread = 0;

  ApiClient get api => _api;
  AuthSession? get session => _session;
  bool get isSignedIn => _session != null;

  int get unread => _unread;

  List<String> get roles => _session?.roles ?? const <String>[];

  bool hasRole(String code) => roles.contains(code);

  /// A1 — étudient.
  bool get isStudent => hasRole('A1');

  /// A2 — enseignant.
  bool get isTeacher => hasRole('A2');

  /// N1 (département), N2 (faculté), N3 (rectorat).
  bool get isAdmin => hasRole('N1') || hasRole('N2') || hasRole('N3');

  bool get canManageSheets => isTeacher || isAdmin;

  String get displayName => _session?.user.displayName ?? '';

  NotificationService get notifications => NotificationService(_api);

  Future<void> completeSignIn(AuthSession session) async {
    _session = session;
    _api.token = session.token;
    await store.saveSession(session);
    notifyListeners();
    await refreshUnread();
  }

  Future<void> signOut() async {
    try {
      await _api.post('/api/v1/auth/logout/');
    } catch (_) {
      // Jeton déjà invalide ou serveur hors ligne : la session locale suffit.
    }
    _session = null;
    _api.token = null;
    _unread = 0;
    await store.clearSession();
    notifyListeners();
  }

  Future<void> refreshUnread() async {
    if (_session == null) {
      _unread = 0;
      notifyListeners();
      return;
    }
    try {
      _unread = await notifications.unreadCount();
    } catch (_) {
      // Réseau indisponible : on conserve le dernier compteur connu.
    }
    notifyListeners();
  }

  Future<void> updateBaseUrl(String value) async {
    final normalized = AppConfig.normalizeBaseUrl(value);
    await store.setBaseUrl(normalized);
    _api.baseUrl = normalized;
    notifyListeners();
  }
}
