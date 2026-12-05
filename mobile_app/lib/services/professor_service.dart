import '../core/api_client.dart';
import '../models/professor_data.dart';
import '../utils/dates.dart';
import '../utils/json_utils.dart';

/// Endpoints de l'espace professeur (A2).
class ProfessorService {
  ProfessorService(this.api);

  final ApiClient api;

  /// `GET /api/v1/mobile/professor/schedule/`
  Future<ProfessorSchedule> schedule() async {
    return ProfessorSchedule.fromJson(
      asStringMap(await api.get('/api/v1/mobile/professor/schedule/')),
    );
  }

  /// `POST /api/v1/mobile/professor/sessions/{id}/qr/start/`
  Future<RollCallSheet> startQr(int sessionId) async {
    return RollCallSheet.fromJson(
      asStringMap(
        await api.post(
          '/api/v1/mobile/professor/sessions/$sessionId/qr/start/',
        ),
      ),
    );
  }

  /// `GET /api/v1/mobile/professor/sessions/{id}/roll-call/`
  Future<RollCallSheet> rollCall(int sessionId) async {
    return RollCallSheet.fromJson(
      asStringMap(
        await api.get(
          '/api/v1/mobile/professor/sessions/$sessionId/roll-call/',
        ),
      ),
    );
  }

  /// `POST .../roll-call/` — bascule Présent / Absent.
  Future<RollCallSheet> toggle(
    int sessionId, {
    required int studentId,
    required String status,
  }) async {
    return RollCallSheet.fromJson(
      asStringMap(
        await api.post(
          '/api/v1/mobile/professor/sessions/$sessionId/roll-call/',
          body: <String, dynamic>{
            'student_id': studentId,
            'status': status,
          },
        ),
      ),
    );
  }

  /// `GET /api/v1/mobile/professor/rollcall-deadlines/`
  Future<List<DeadlineAlert>> deadlines() async {
    final payload = asStringMap(
      await api.get('/api/v1/mobile/professor/rollcall-deadlines/'),
    );
    return asList(payload['alerts'])
        .map((item) => DeadlineAlert.fromJson(asStringMap(item)))
        .toList();
  }

  /// `GET /api/v1/mobile/professor/attendance/history/`
  Future<List<HistorySheet>> history() async {
    final payload = asStringMap(
      await api.get('/api/v1/mobile/professor/attendance/history/'),
    );
    return asList(payload['sheets'])
        .map((item) => HistorySheet.fromJson(asStringMap(item)))
        .toList();
  }

  /// Feature #1 — annonce immédiate à un groupe / une section.
  Future<Map<String, dynamic>> announce({
    required String specialtyCode,
    required String section,
    required String group,
    required String title,
    required String message,
  }) async {
    return asStringMap(
      await api.post(
        '/api/v1/mobile/professor/announcements/',
        body: <String, dynamic>{
          'specialty_code': specialtyCode,
          'section': section,
          'group': group,
          'title': title,
          'message': message,
        },
      ),
    );
  }

  /// Feature #2 — demande de rattrapage / changement de salle.
  Future<Map<String, dynamic>> requestScheduleChange({
    required String kind,
    int? sessionId,
    required DateTime preferredDate,
    required String startTime,
    required String endTime,
    required String room,
    required String reason,
  }) async {
    return asStringMap(
      await api.post(
        '/api/v1/mobile/professor/schedule-requests/',
        body: <String, dynamic>{
          'kind': kind,
          if (sessionId != null) 'session_id': sessionId,
          'preferred_date': isoDay(preferredDate),
          'start_time': startTime,
          'end_time': endTime,
          'room': room,
          'reason': reason,
        },
      ),
    );
  }

  /// Feature #3 — déclaration anticipée d'absence.
  Future<Map<String, dynamic>> declareAbsence({
    required DateTime date,
    required String reason,
    int? sessionId,
  }) async {
    return asStringMap(
      await api.post(
        '/api/v1/mobile/professor/absence-declarations/',
        body: <String, dynamic>{
          'date': isoDay(date),
          'reason': reason,
          if (sessionId != null) 'session_ids': <int>[sessionId],
        },
      ),
    );
  }
}
