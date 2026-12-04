import '../utils/json_utils.dart';

/// Compte authentifié, tel que renvoyé par `UserSerializer`.
class UserProfile {
  const UserProfile({
    required this.id,
    required this.matricule,
    required this.fullName,
    this.email,
    this.roleCodes = const <String>[],
  });

  final int id;
  final String matricule;
  final String fullName;
  final String? email;
  final List<String> roleCodes;

  String get displayName => fullName.isNotEmpty ? fullName : matricule;

  factory UserProfile.fromJson(Map<String, dynamic> json) {
    final first = (json['first_name'] ?? '').toString().trim();
    final last = (json['last_name'] ?? '').toString().trim();
    final full = (json['nom_complet'] ?? '').toString().trim();
    return UserProfile(
      id: asInt(json['id']),
      matricule: (json['matricule'] ?? '').toString(),
      fullName: full.isNotEmpty ? full : '$first $last'.trim(),
      email: json['email']?.toString(),
      roleCodes: stringList(json['role_codes']),
    );
  }

  Map<String, dynamic> toJson() => <String, dynamic>{
        'id': id,
        'matricule': matricule,
        'nom_complet': fullName,
        'email': email,
        'role_codes': roleCodes,
      };
}

/// Session locale : jeton DRF + profil + rôles et permissions résolus.
class AuthSession {
  const AuthSession({
    required this.token,
    required this.user,
    required this.roles,
    required this.permissions,
  });

  final String token;
  final UserProfile user;
  final List<String> roles;
  final List<String> permissions;

  factory AuthSession.fromJson(Map<String, dynamic> json) => AuthSession(
        token: (json['token'] ?? '').toString(),
        user: UserProfile.fromJson(asStringMap(json['user'])),
        roles: stringList(json['roles']),
        permissions: stringList(json['permissions']),
      );

  Map<String, dynamic> toJson() => <String, dynamic>{
        'token': token,
        'user': user.toJson(),
        'roles': roles,
        'permissions': permissions,
      };
}
