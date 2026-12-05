import '../utils/json_utils.dart';

/// Séance de l'emploi du temps étudiant (CM / TD / TP / EMD).
class TimetableSession {
  const TimetableSession({
    required this.id,
    required this.moduleCode,
    required this.moduleName,
    required this.type,
    required this.typeLabel,
    required this.roomCode,
    required this.roomName,
    required this.startTime,
    required this.endTime,
    required this.groupLabel,
    required this.isExam,
    this.date,
  });

  final int id;
  final String moduleCode;
  final String moduleName;
  final String type;
  final String typeLabel;
  final String roomCode;
  final String roomName;
  final String startTime;
  final String endTime;
  final String groupLabel;
  final bool isExam;
  final DateTime? date;

  factory TimetableSession.fromJson(Map<String, dynamic> json) =>
      TimetableSession(
        id: asInt(json['id']),
        moduleCode: (json['module_code'] ?? '').toString(),
        moduleName: (json['module_name'] ?? '').toString(),
        type: (json['session_type'] ?? '').toString(),
        typeLabel: (json['session_type_label'] ?? '').toString(),
        roomCode: (json['room_code'] ?? json['room_name'] ?? '').toString(),
        roomName: (json['room_name'] ?? '').toString(),
        startTime: _shortTime(json['start_time']),
        endTime: _shortTime(json['end_time']),
        groupLabel: (json['group_label'] ?? json['group'] ?? '').toString(),
        isExam: asBool(json['is_exam']) ||
            (json['session_type'] ?? '').toString() == 'EMD',
        date: asDate(json['date'] ?? json['session_date']),
      );
}

class TimetableDay {
  const TimetableDay({
    required this.date,
    required this.weekday,
    required this.sessions,
  });

  final DateTime? date;
  final int weekday;
  final List<TimetableSession> sessions;

  factory TimetableDay.fromJson(Map<String, dynamic> json) => TimetableDay(
        date: asDate(json['date']),
        weekday: asInt(json['weekday']),
        sessions: asList(json['sessions'])
            .map((item) => TimetableSession.fromJson(asStringMap(item)))
            .toList(),
      );
}

class TimetableWeek {
  const TimetableWeek({
    required this.weekStart,
    required this.weekEnd,
    required this.days,
  });

  final DateTime? weekStart;
  final DateTime? weekEnd;
  final List<TimetableDay> days;

  int get count => days.fold<int>(0, (sum, day) => sum + day.sessions.length);

  List<TimetableDay> get activeDays =>
      days.where((day) => day.sessions.isNotEmpty).toList();

  factory TimetableWeek.fromJson(Map<String, dynamic> json) => TimetableWeek(
        weekStart: asDate(json['week_start']),
        weekEnd: asDate(json['week_end']),
        days: asList(json['days'])
            .map((item) => TimetableDay.fromJson(asStringMap(item)))
            .toList(),
      );
}

/// Note d'un module — lecture seule dans l'application.
class GradeRow {
  const GradeRow({
    required this.moduleCode,
    required this.moduleName,
    required this.td,
    required this.tp,
    required this.exam,
    required this.average,
    required this.credits,
  });

  final String moduleCode;
  final String moduleName;
  final String td;
  final String tp;
  final String exam;
  final String average;
  final int credits;

  factory GradeRow.fromJson(Map<String, dynamic> json) => GradeRow(
        moduleCode: (json['module_code'] ?? '').toString(),
        moduleName: (json['module_name'] ?? '').toString(),
        td: formatMark(json['td']),
        tp: formatMark(json['tp']),
        exam: formatMark(json['exam']),
        average: formatMark(json['moyenne']),
        credits: asInt(json['credits']),
      );
}

/// Compteur d'absences d'un module avec le seuil d'exclusion.
class AbsenceRow {
  const AbsenceRow({
    required this.moduleCode,
    required this.moduleName,
    required this.totalSessions,
    required this.justified,
    required this.unjustified,
    required this.pending,
    required this.atRisk,
    required this.excluded,
    required this.threshold,
    required this.exclusionLabel,
    required this.absenceRate,
  });

  final String moduleCode;
  final String moduleName;
  final int totalSessions;
  final int justified;
  final int unjustified;
  final int pending;
  final bool atRisk;
  final bool excluded;
  final int threshold;
  final String exclusionLabel;
  final double absenceRate;

  factory AbsenceRow.fromJson(Map<String, dynamic> json) => AbsenceRow(
        moduleCode: (json['module_code'] ?? '').toString(),
        moduleName: (json['module_name'] ?? '').toString(),
        totalSessions: asInt(json['total_sessions']),
        justified: asInt(json['justified_count']),
        unjustified: asInt(json['unjustified_count']),
        pending: asInt(json['pending_count']),
        atRisk: asBool(json['at_exclusion_risk']),
        excluded: asBool(json['excluded']),
        threshold: asInt(json['threshold']),
        exclusionLabel: (json['exclusion_label'] ?? '').toString(),
        absenceRate: asDouble(json['absence_rate']),
      );
}

class ExamRow {
  const ExamRow({
    required this.moduleName,
    required this.roomCode,
    required this.startTime,
    required this.endTime,
    required this.typeLabel,
    this.date,
  });

  final String moduleName;
  final String roomCode;
  final String startTime;
  final String endTime;
  final String typeLabel;
  final DateTime? date;

  factory ExamRow.fromJson(Map<String, dynamic> json) => ExamRow(
        moduleName: (json['module_name'] ?? '').toString(),
        roomCode: (json['room_code'] ?? json['room_name'] ?? '').toString(),
        startTime: _shortTime(json['start_time']),
        endTime: _shortTime(json['end_time']),
        typeLabel: (json['session_type_label'] ?? '').toString(),
        date: asDate(json['date'] ?? json['session_date']),
      );
}

class ResourceRow {
  const ResourceRow({
    required this.id,
    required this.title,
    required this.moduleName,
    required this.category,
    required this.extension,
    required this.fileName,
    required this.versionNumber,
  });

  final int id;
  final String title;
  final String moduleName;
  final String category;
  final String extension;
  final String fileName;
  final int versionNumber;

  factory ResourceRow.fromJson(Map<String, dynamic> json) {
    final version = asStringMap(json['version_actuelle']);
    return ResourceRow(
      id: asInt(json['id']),
      title: (json['titre'] ?? '').toString(),
      moduleName: (json['module_nom'] ?? '').toString(),
      category: (json['categorie_nom'] ?? '').toString(),
      extension: (version['extension'] ?? '').toString(),
      fileName: (version['nom_original'] ?? '').toString(),
      versionNumber: asInt(version['version_number']),
    );
  }
}

String formatMark(dynamic value) {
  if (value == null) {
    return '—';
  }
  if (value is num) {
    final rounded = (value * 100).round() / 100;
    return rounded.toStringAsFixed(rounded == rounded.roundToDouble() ? 0 : 2);
  }
  return value.toString();
}

String _shortTime(dynamic value) {
  final raw = value?.toString() ?? '';
  return raw.length >= 5 ? raw.substring(0, 5) : raw;
}
