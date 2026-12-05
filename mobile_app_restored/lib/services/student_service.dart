import 'dart:typed_data';

import '../core/api_client.dart';
import '../models/student_data.dart';
import '../utils/dates.dart';
import '../utils/json_utils.dart';

/// Endpoints de l'espace étudiant (A1).
class StudentService {
  StudentService(this.api);

  final ApiClient api;

  /// `GET /api/v1/auth/me/`
  Future<Map<String, dynamic>> profile() async {
    final payload = asStringMap(await api.get('/api/v1/auth/me/'));
    final user = asStringMap(payload['user']);
    return <String, dynamic>{
      'academic': <String, dynamic>{
        'full_name': (user['nom_complet'] ?? '').toString(),
        'matricule': (user['matricule'] ?? '').toString(),
      },
    };
  }

  /// `GET /api/v1/schedule/timetable/week/?date=AAAA-MM-JJ`
  Future<TimetableWeek> timetable({DateTime? date}) async {
    return TimetableWeek.fromJson(await timetableRaw(date: date));
  }

  /// Réponse brute de l'emploi du temps (pour le cache hors ligne).
  Future<Map<String, dynamic>> timetableRaw({DateTime? date}) async {
    return asStringMap(
      await api.get(
        '/api/v1/schedule/timetable/week/',
        query: date == null ? null : <String, String>{'date': isoDay(date)},
      ),
    );
  }

  /// `GET /api/v1/assessments/grades/mine/`
  Future<List<GradeRow>> grades() async {
    return asList(await api.get('/api/v1/assessments/grades/mine/'))
        .map((item) => GradeRow.fromJson(asStringMap(item)))
        .toList();
  }

  /// `GET /api/v1/presences/counters/`
  Future<List<AbsenceRow>> absences() async {
    final counters = await api.get('/api/v1/presences/counters/');
    return asList(counters).map((item) {
      final counter = asStringMap(item);
      return AbsenceRow.fromJson(<String, dynamic>{
        ...counter,
        'module_name': counter['module_label'],
        'at_exclusion_risk': counter['threshold_reached'],
        'threshold': counter['threshold_value'],
      });
    }).toList();
  }

  /// `POST /api/v1/presences/qr/scan/`
  Future<Map<String, dynamic>> scan(String token) async {
    return asStringMap(
      await api.post(
        '/api/v1/presences/qr/scan/',
        body: <String, dynamic>{'token': token.trim()},
      ),
    );
  }

  /// `GET /api/v1/assessments/exams/mine/`
  Future<List<ExamRow>> exams() async {
    return asList(await api.get('/api/v1/assessments/exams/mine/'))
        .map((item) => ExamRow.fromJson(asStringMap(item)))
        .toList();
  }

  /// `GET /api/v1/resources/mine/`
  Future<List<ResourceRow>> resources() async {
    return asList(await api.get('/api/v1/resources/mine/'))
        .map((item) => ResourceRow.fromJson(asStringMap(item)))
        .toList();
  }

  /// `GET /api/v1/resources/{id}/versions/{version}/download/`
  Future<Uint8List> downloadResource(ResourceRow resource) {
    return api.getBytes(
      '/api/v1/resources/${resource.id}/versions/'
      '${resource.versionNumber}/download/',
    );
  }
}
