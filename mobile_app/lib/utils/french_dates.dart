/// Formatage manuel en français : évite d'initialiser les données de locale
/// `intl` au démarrage.
library;

const List<String> _weekdays = <String>[
  'lundi',
  'mardi',
  'mercredi',
  'jeudi',
  'vendredi',
  'samedi',
  'dimanche',
];

const List<String> _months = <String>[
  'janvier',
  'février',
  'mars',
  'avril',
  'mai',
  'juin',
  'juillet',
  'août',
  'septembre',
  'octobre',
  'novembre',
  'décembre',
];

String twoDigits(int value) => value.toString().padLeft(2, '0');

String ymd(DateTime date) =>
    '${date.year.toString().padLeft(4, '0')}-${twoDigits(date.month)}-${twoDigits(date.day)}';

String weekdayLabel(DateTime date) => _weekdays[(date.weekday - 1) % 7];

String monthLabel(DateTime date) => _months[(date.month - 1) % 12];

String dayMonth(DateTime date) => '${date.day} ${monthLabel(date)}';

String fullDate(DateTime date) =>
    '${weekdayLabel(date)} ${dayMonth(date)} ${date.year}';

String shortDate(DateTime date) => '${twoDigits(date.day)}/${twoDigits(date.month)}';

String timeLabel(DateTime date) => '${twoDigits(date.hour)}:${twoDigits(date.minute)}';

String dateTimeLabel(DateTime? date) =>
    date == null ? '' : '${shortDate(date)} à ${timeLabel(date)}';

String rangeLabel(DateTime start, DateTime end) {
  if (start.month == end.month) {
    return '${start.day} – ${end.day} ${monthLabel(end)} ${end.year}';
  }
  return '${dayMonth(start)} – ${dayMonth(end)} ${end.year}';
}
