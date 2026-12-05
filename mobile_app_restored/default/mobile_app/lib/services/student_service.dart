import '../core/api_client.dart';
import '../models/student_data.dart';
import '../utils/dates.dart';
import '../utils/json_utils.dart';

/// Endpoints de l'espace étudiant (A1).
class StudentService {
  StudentService(this.api);

  final ApiClient api;

  /// `GET /api/v1/mobile/student/profile/`
  Future<Map<String, dynamic>> profile() async {
    return asStringMap(await api.get('/api/v1/mobile/student/profile/'));
  }

  /// `GET /api/v1/mobile/student/timetable/?date=AAAA-MM-JJ`
  Future<TimetableWeek> timetable({DateTime? date}) async {
    return TimetableWeek.fromJson(await timetableRaw(date: date));
  }

  /// Réponse brute de l'emploi du temps (pour le cache hors ligne).
  Future<Map<String, dynamic>> timetableRaw({DateTime? date}) async {
    return asStringMap(
      await api.get(
        '/api/v1/mobile/student/timetable/',
        query: date == null ? null : <String, String>{'date': isoDay(date)},
      ),
    );
  }

  /// `GET /api/v1/mobile/student/grades/` (lecture seule).
  Future<List<GradeRow>> grades() async {
    final payload = asStringMap(
      await api.get('/api/v1/mobile/student/grades/'),
    );
    return asList(payload['grades'])
        .map((item) => GradeRow.fromJson(asStringMap(item)))
        .toList();
  }

  /// `GET /api/v1/mobile/student/absences/`
  Future<List<AbsenceRow>> absences() async {
    final payload = asStringMap(
      await api.get('/api/v1/mobile/student/absences/'),
    );
    return asList(payload['counters'])
        .map((item) => AbsenceRow.fromJson(asStringMap(item)))
        .toList();
  }

  /// `POST /api/v1/mobile/student/attendance/scan/`
  Future<Map<String, dynamic>> scan(String token) async {
    return asStringMap(
      await api.post(
        '/api/v1/mobile/student/attendance/scan/',
        body: <String, dynamic>{'token': token.trim()},
      ),
    );
  }

  /// `GET /api/v1/mobile/exams/` (EMD de la spécialité).
  Future<List<ExamRow>> exams() async {
    final payload = asStringMap(await api.get('/api/v1/mobile/exams/'));
    return asList(payload['exams'])
        .map((item) => ExamRow.fromJson(asStringMap(item)))
        .toList();
  }

  /// `GET /api/v1/mobile/resources/`
  Future<List<ResourceRow>> resources() async {
    final payload = asStringMap(
      await api.get('/api/v1/mobile/resources/'),
    );
    return asList(payload['resources'])
        .map((item) => ResourceRow.fromJson(asStringMap(item)))
        .toList();
  }
}
