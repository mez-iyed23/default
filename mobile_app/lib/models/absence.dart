import '../utils/json_utils.dart';

/// Absence d'un étudiant (`GET /api/v1/attendance/me/absences/`).
class Absence {
  const Absence({
    required this.recordId,
    required this.sessionId,
    required this.moduleLabel,
    required this.groupLabel,
    required this.absenceState,
    required this.canSubmit,
    this.sessionDate,
    this.deadlineAt,
    this.justificationStatus,
  });

  final int recordId;
  final int sessionId;
  final String moduleLabel;
  final String groupLabel;
  final String absenceState;
  final bool canSubmit;
  final DateTime? sessionDate;
  final DateTime? deadlineAt;
  final String? justificationStatus;

  bool get hasJustification =>
      justificationStatus != null && justificationStatus!.isNotEmpty;

  factory Absence.fromJson(Map<String, dynamic> json) {
    final justification = asStringMap(json['justification']);
    final status = justification['status']?.toString();
    return Absence(
      recordId: asInt(json['record_id']),
      sessionId: asInt(json['session_id']),
      moduleLabel: (json['module_label'] ?? '').toString(),
      groupLabel: (json['group_label'] ?? '').toString(),
      absenceState: (json['absence_state'] ?? '').toString(),
      canSubmit: asBool(json['can_submit']),
      sessionDate: asDate(json['session_date']),
      deadlineAt: asDate(json['deadline_at']),
      justificationStatus: (status == null || status.isEmpty) ? null : status,
    );
  }
}

/// Libellé français d'un statut de justificatif.
String justificationLabel(String status) {
  switch (status.toUpperCase()) {
    case 'PENDING':
    case 'SUBMITTED':
      return 'Justificatif en attente';
    case 'APPROVED':
    case 'ACCEPTED':
      return 'Justificatif accepté';
    case 'REJECTED':
    case 'REFUSED':
      return 'Justificatif refusé';
    default:
      return status;
  }
}
