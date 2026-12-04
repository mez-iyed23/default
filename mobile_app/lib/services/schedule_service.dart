import '../core/api_client.dart';
import '../models/schedule.dart';
import '../utils/french_dates.dart';
import '../utils/json_utils.dart';

/// Emploi du temps (M1) et annulation de séance.
class ScheduleService {
  ScheduleService(this.api);

  final ApiClient api;

  /// `GET /api/v1/schedule/timetable/week/?date=YYYY-MM-DD`
  Future<TimetableWeek> week(DateTime anchor) async {
    final data = await api.get(
      '/api/v1/schedule/timetable/week/',
      query: <String, String>{'date': ymd(anchor)},
    );
    return TimetableWeek.fromJson(asStringMap(data));
  }

  /// `POST /api/v1/schedule/sessions/{id}/cancel/` `{reason}`
  ///
  /// Réservé aux rôles de pilotage (N1, N2, N3).
  Future<void> cancel(int sessionId, String reason) async {
    await api.post(
      '/api/v1/schedule/sessions/$sessionId/cancel/',
      body: <String, dynamic>{'reason': reason.trim()},
    );
  }
}
