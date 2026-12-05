import '../utils/json_utils.dart';

/// Session authentifiée : jeton DRF, rôle (A1/A2) et profil complet.
class MobileSession {
  const MobileSession({
    required this.token,
    required this.role,
    required this.roles,
    required this.profile,
  });

  final String token;
  final String role;
  final List<String> roles;
  final Map<String, dynamic> profile;

  bool get isStudent =>
      role.toUpperCase() == 'A1' ||
      roles.map((code) => code.toUpperCase()).contains('A1');

  bool get isProfessor =>
      role.toUpperCase() == 'A2' ||
      roles.map((code) => code.toUpperCase()).contains('A2');

  String get roleLabel => isStudent
      ? 'فضاء الطالب'
      : isProfessor
          ? 'فضاء الأستاذ'
          : '';

  String get fullName => (profile['full_name'] ?? '').toString();

  String get matricule => (profile['matricule'] ?? '').toString();

  int get level => asInt(profile['level']);

  String get levelLabel => (profile['level_label'] ?? '').toString();

  String get specialty => (profile['specialty'] ?? '').toString();

  String get specialtyCode => (profile['specialty_code'] ?? '').toString();

  String get section => (profile['section'] ?? '').toString();

  String get group => (profile['group'] ?? '').toString();

  String get academicYear => (profile['academic_year'] ?? '').toString();

  String get rank => (profile['rank'] ?? '').toString();

  String get department => (profile['department'] ?? '').toString();

  /// Modules enseignés (professeur) : code, nom, section, niveau.
  List<Map<String, dynamic>> get assignedModules => asList(
        profile['assigned_modules'],
      ).map(asStringMap).toList();

  Map<String, dynamic> toJson() => <String, dynamic>{
        'token': token,
        'role': role,
        'roles': roles,
        'profile': profile,
      };

  factory MobileSession.fromJson(Map<String, dynamic> json) => MobileSession(
        token: (json['token'] ?? '').toString(),
        role: (json['role'] ?? '').toString(),
        roles: stringList(json['roles']),
        profile: asStringMap(json['profile']),
      );
}
