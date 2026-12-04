import '../core/api_client.dart';
import '../core/api_exception.dart';
import '../models/auth_session.dart';
import '../utils/json_utils.dart';

/// Authentification DRF par jeton.
class AuthService {
  AuthService(this.api);

  final ApiClient api;

  /// `POST /api/v1/auth/login/` `{matricule, password}` → `{token, user}`.
  Future<AuthSession> login({
    required String matricule,
    required String password,
  }) async {
    final payload = asStringMap(
      await api.post(
        '/api/v1/auth/login/',
        body: <String, dynamic>{
          'matricule': matricule.trim(),
          'password': password,
        },
      ),
    );

    final token = (payload['token'] ?? '').toString();
    if (token.isEmpty) {
      throw const ApiException('Réponse de connexion invalide.');
    }
    api.token = token;

    final loginUser = UserProfile.fromJson(asStringMap(payload['user']));
    var roles = loginUser.roleCodes;
    var permissions = const <String>[];

    try {
      final me = asStringMap(await api.get('/api/v1/auth/me/'));
      final meRoles = stringList(me['roles']);
      if (meRoles.isNotEmpty) {
        roles = meRoles;
      }
      permissions = stringList(me['permissions']);
      final meUser = asStringMap(me['user']);
      if (meUser.isNotEmpty) {
        return AuthSession(
          token: token,
          user: UserProfile.fromJson(meUser),
          roles: roles,
          permissions: permissions,
        );
      }
    } on ApiException {
      // Le profil renvoyé par /login reste exploitable si /me échoue.
      api.token = token;
    }

    return AuthSession(
      token: token,
      user: loginUser,
      roles: roles,
      permissions: permissions,
    );
  }

  /// `POST /api/v1/auth/logout/` invalide le jeton côté serveur.
  Future<void> logout() async {
    await api.post('/api/v1/auth/logout/');
  }
}
