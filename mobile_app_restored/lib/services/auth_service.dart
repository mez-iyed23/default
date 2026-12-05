import '../core/api_client.dart';
import '../core/api_exception.dart';
import '../models/mobile_session.dart';
import '../utils/json_utils.dart';

/// Authentification du portail mobile (étudiant A1 / professeur A2).
class AuthService {
  AuthService(this.api);

  final ApiClient api;

  Future<MobileSession> login({
    required String matricule,
    required String password,
    required String portal,
  }) async {
    final payload = asStringMap(
      await api.post(
        '/api/v1/auth/login/',
        body: <String, dynamic>{
          'matricule': matricule.trim(),
          'password': password,
          'portal': portal,
        },
      ),
    );

    final token = (payload['token'] ?? '').toString();
    if (token.isEmpty) {
      throw const ApiException('استجابة تسجيل الدخول غير صالحة.');
    }
    api.token = token;

    final user = asStringMap(payload['user']);
    final roles = stringList(user['role_codes']);
    final session = MobileSession(
      token: token,
      role: roles.isEmpty ? '' : roles.first,
      roles: roles,
      profile: <String, dynamic>{
        'full_name': (user['nom_complet'] ?? '').toString(),
        'matricule': (user['matricule'] ?? '').toString(),
      },
    );
    if (session.role.isEmpty) {
      throw const ApiException('دور الحساب غير محدد.');
    }
    if ((portal == 'student' && !session.isStudent) ||
        (portal == 'professor' && !session.isProfessor)) {
      throw const ApiException(
        'هذا الحساب لا ينتمي إلى الفضاء المختار.',
      );
    }
    return session;
  }

  /// `POST /api/v1/auth/logout/` invalide le jeton côté serveur.
  Future<void> logout() async {
    await api.post('/api/v1/auth/logout/');
  }
}
