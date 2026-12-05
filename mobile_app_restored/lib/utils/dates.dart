const List<String> kWeekdaysAr = <String>[
  'الاثنين',
  'الثلاثاء',
  'الأربعاء',
  'الخميس',
  'الجمعة',
  'السبت',
  'الأحد',
];

const Map<String, List<String>> _weekdaysByLocale = <String, List<String>>{
  'en': <String>[
    'Monday',
    'Tuesday',
    'Wednesday',
    'Thursday',
    'Friday',
    'Saturday',
    'Sunday',
  ],
  'fr': <String>[
    'lundi',
    'mardi',
    'mercredi',
    'jeudi',
    'vendredi',
    'samedi',
    'dimanche',
  ],
  'ar': kWeekdaysAr,
};

String isoDay(DateTime day) {
  final month = day.month.toString().padLeft(2, '0');
  final date = day.day.toString().padLeft(2, '0');
  return '${day.year}-$month-$date';
}

String shortDay(DateTime? day) {
  if (day == null) {
    return '—';
  }
  final date = day.day.toString().padLeft(2, '0');
  final month = day.month.toString().padLeft(2, '0');
  return '$date/$month/${day.year}';
}

String shortDateTime(DateTime? value) {
  if (value == null) {
    return '';
  }
  final hour = value.hour.toString().padLeft(2, '0');
  final minute = value.minute.toString().padLeft(2, '0');
  return '${shortDay(value)} $hour:$minute';
}

String weekdayLabel(DateTime? day, [String languageCode = 'ar']) {
  if (day == null) {
    return '';
  }
  final weekdays = _weekdaysByLocale[languageCode] ?? kWeekdaysAr;
  return weekdays[day.weekday - 1];
}

String weekRangeLabel(
  DateTime? start,
  DateTime? end, [
  String languageCode = 'ar',
]) {
  if (start == null || end == null) {
    switch (languageCode) {
      case 'en':
        return 'Week';
      case 'fr':
        return 'Semaine';
      default:
        return 'الأسبوع';
    }
  }
  return '${shortDay(start)} — ${shortDay(end)}';
}

String countdown(int seconds) {
  final safe = seconds < 0 ? 0 : seconds;
  final minutes = (safe ~/ 60).toString().padLeft(2, '0');
  final rest = (safe % 60).toString().padLeft(2, '0');
  return '$minutes:$rest';
}
