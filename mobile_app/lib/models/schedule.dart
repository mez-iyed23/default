import '../utils/json_utils.dart';
import '../utils/french_dates.dart';

/// Séance d'emploi du temps (`ScheduleSessionSerializer`).
class ScheduleSession {
  const ScheduleSession({
    required this.id,
    required this.moduleName,
    required this.moduleCode,
    required this.teacherName,
    required this.roomCode,
    required this.groupLabel,
    required this.startTime,
    required this.endTime,
    required this.status,
    required this.statusLabel,
    required this.sessionTypeLabel,
    this.cancellationReason,
    this.date,
  });

  final int id;
  final String moduleName;
  final String moduleCode;
  final String teacherName;
  final String roomCode;
  final String groupLabel;
  final String startTime;
  final String endTime;
  final String status;
  final String statusLabel;
  final String sessionTypeLabel;
  final String? cancellationReason;
  final DateTime? date;

  bool get isCancelled => status.toUpperCase() == 'CANCELLED';

  factory ScheduleSession.fromJson(Map<String, dynamic> json) {
    final rawStatus = (json['status'] ?? '').toString();
    final label = (json['status_label'] ?? '').toString();
    return ScheduleSession(
      id: asInt(json['id']),
      moduleName: (json['module_name'] ?? json['module_code'] ?? '').toString(),
      moduleCode: (json['module_code'] ?? '').toString(),
      teacherName: (json['teacher_name'] ?? '').toString(),
      roomCode: (json['room_code'] ?? json['room_name'] ?? '').toString(),
      groupLabel: (json['group'] ?? json['group_label'] ?? '').toString(),
      startTime: _shortTime(json['start_time']),
      endTime: _shortTime(json['end_time']),
      status: rawStatus,
      statusLabel: label.isNotEmpty ? label : rawStatus,
      sessionTypeLabel: (json['session_type_label'] ?? '').toString(),
      cancellationReason: json['cancellation_reason']?.toString(),
      date: asDate(json['date'] ?? json['session_date']),
    );
  }
}

String _shortTime(dynamic value) {
  final raw = value?.toString() ?? '';
  return raw.length >= 5 ? raw.substring(0, 5) : raw;
}

class TimetableDay {
  const TimetableDay({
    required this.date,
    required this.weekday,
    required this.sessions,
  });

  final DateTime? date;
  final int weekday;
  final List<ScheduleSession> sessions;

  factory TimetableDay.fromJson(Map<String, dynamic> json) => TimetableDay(
        date: asDate(json['date']),
        weekday: asInt(json['weekday']),
        sessions: asList(json['sessions'])
            .map((item) => ScheduleSession.fromJson(asStringMap(item)))
            .toList(),
      );
}

/// `GET /api/v1/schedule/timetable/week/?date=YYYY-MM-DD`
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

  bool get isEmpty => count == 0;

  List<TimetableDay> get daysWithSessions =>
      days.where((day) => day.sessions.isNotEmpty).toList();

  String get label {
    final start = weekStart;
    final end = weekEnd;
    if (start == null || end == null) {
      return 'Semaine';
    }
    return rangeLabel(start, end);
  }

  factory TimetableWeek.fromJson(Map<String, dynamic> json) => TimetableWeek(
        weekStart: asDate(json['week_start']),
        weekEnd: asDate(json['week_end']),
        days: asList(json['days'])
            .map((item) => TimetableDay.fromJson(asStringMap(item)))
            .toList(),
      );
}
