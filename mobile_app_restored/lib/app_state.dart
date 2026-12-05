import 'package:material_ui/material_ui.dart';

import 'core/api_client.dart';
import 'core/app_config.dart';
import 'core/session_store.dart';
import 'models/mobile_session.dart';
import 'services/auth_service.dart';
import 'services/notification_service.dart';
import 'services/professor_service.dart';
import 'services/student_service.dart';

/// État applicatif : session double rôle, client Dio, thème et non-lus.
class AppState extends ChangeNotifier {
  AppState(this.store)
      : _api = ApiClient(baseUrl: store.baseUrl),
        _themeMode = store.themeMode,
        _locale = store.locale {
    _session = store.readSession();
    _api.token = _session?.token;
  }

  final SessionStore store;
  final ApiClient _api;

  MobileSession? _session;
  int _unread = 0;
  ThemeMode _themeMode;
  Locale _locale;

  ApiClient get api => _api;
  MobileSession? get session => _session;
  bool get isSignedIn => _session != null;

  int get unread => _unread;
  ThemeMode get themeMode => _themeMode;
  Locale get locale => _locale;

  List<String> get roles => _session?.roles ?? const <String>[];

  bool hasRole(String code) => roles.contains(code);

  bool get isStudent => _session?.isStudent ?? false;
  bool get isProfessor => _session?.isProfessor ?? false;

  String get displayName => _session?.fullName ?? '';

  StudentService get student => StudentService(_api);
  ProfessorService get professor => ProfessorService(_api);
  NotificationService get notifications => NotificationService(_api);

  AuthService get auth => AuthService(_api);

  Future<void> completeSignIn(MobileSession session) async {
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

  Future<void> toggleTheme() async {
    final next =
        _themeMode == ThemeMode.dark ? ThemeMode.light : ThemeMode.dark;
    await setThemeMode(next);
  }

  Future<void> setThemeMode(ThemeMode mode) async {
    _themeMode = mode;
    await store.setThemeMode(mode);
    notifyListeners();
  }

  Future<void> setLocale(Locale locale) async {
    const supportedLanguages = <String>{'en', 'fr', 'ar'};
    if (!supportedLanguages.contains(locale.languageCode)) {
      throw ArgumentError.value(locale, 'locale', 'Unsupported language');
    }
    final nextLocale = Locale(locale.languageCode);
    await store.setLocale(nextLocale);
    _locale = nextLocale;
    notifyListeners();
  }
}
