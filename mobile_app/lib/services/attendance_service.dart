import '../core/api_client.dart';
import '../models/absence.dart';
import '../models/attendance_sheet.dart';
import '../models/qr_state.dart';
import '../utils/json_utils.dart';

/// Présences (M2) : absences étudiant, feuilles enseignant et QR dynamique.
class AttendanceService {
  AttendanceService(this.api);

  final ApiClient api;

  /// `GET /api/v1/attendance/me/absences/` — rôle A1 uniquement.
  Future<List<Absence>> myAbsences() async {
    final data = asStringMap(await api.get('/api/v1/attendance/me/absences/'));
    return asList(data['absences'])
        .map((item) => Absence.fromJson(asStringMap(item)))
        .toList();
  }

  /// `GET /api/v1/attendance/sessions/` — enseignants et pilotage.
  Future<List<AttendanceSheet>> sheets() async {
    final data = await api.get('/api/v1/attendance/sessions/');
    return asList(data)
        .map((item) => AttendanceSheet.fromJson(asStringMap(item)))
        .toList();
  }

  /// `POST /api/v1/attendance/sessions/{id}/qr/start/`
  Future<QrState> startQr(int sheetId) async {
    final data = await api.post(
      '/api/v1/attendance/sessions/$sheetId/qr/start/',
    );
    return QrState.fromJson(asStringMap(data));
  }

  /// `GET /api/v1/attendance/sessions/{id}/qr/` — jeton courant + SVG.
  Future<QrState> qrState(int sheetId) async {
    final data = await api.get('/api/v1/attendance/sessions/$sheetId/qr/');
    return QrState.fromJson(asStringMap(data));
  }

  /// `POST /api/v1/attendance/sessions/{id}/qr/close/`
  Future<void> closeQr(int sheetId) async {
    await api.post('/api/v1/attendance/sessions/$sheetId/qr/close/');
  }

  /// `POST /api/v1/attendance/qr/scan/` `{token}` — rôle A1 uniquement.
  Future<ScanResult> scan(String token) async {
    final data = await api.post(
      '/api/v1/attendance/qr/scan/',
      body: <String, dynamic>{'token': token.trim()},
    );
    return ScanResult.fromJson(asStringMap(data));
  }
}
