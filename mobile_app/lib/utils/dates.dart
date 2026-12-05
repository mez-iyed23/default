const List<String> kWeekdaysAr = <String>[
  'الاثنين',
  'الثلاثاء',
  'الأربعاء',
  'الخميس',
  'الجمعة',
  'السبت',
  'الأحد',
];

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

String weekdayLabel(DateTime? day) {
  if (day == null) {
    return '';
  }
  return kWeekdaysAr[day.weekday - 1];
}

String weekRangeLabel(DateTime? start, DateTime? end) {
  if (start == null || end == null) {
    return 'الأسبوع';
  }
  return '${shortDay(start)} — ${shortDay(end)}';
}

String countdown(int seconds) {
  final safe = seconds < 0 ? 0 : seconds;
  final minutes = (safe ~/ 60).toString().padLeft(2, '0');
  final rest = (safe % 60).toString().padLeft(2, '0');
  return '$minutes:$rest';
}
