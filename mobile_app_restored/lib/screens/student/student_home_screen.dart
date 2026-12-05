import 'package:material_ui/material_ui.dart';

import '../../core/app_scope.dart';
import '../../l10n/app_strings.dart';
import '../../widgets/common.dart';
import '../shared/notifications_screen.dart';
import 'scan_screen.dart';
import 'student_pages.dart';
import 'timetable_screen.dart';

class StudentHomeScreen extends StatefulWidget {
  const StudentHomeScreen({super.key});

  @override
  State<StudentHomeScreen> createState() => _StudentHomeScreenState();
}

class _StudentHomeScreenState extends State<StudentHomeScreen> {
  Map<String, dynamic>? _profile;
  Object? _error;
  bool _loading = true;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    final state = AppScope.read(context);
    if (mounted) {
      setState(() {
        _loading = _profile == null;
        _error = null;
      });
    }
    try {
      final profile = await state.student.profile();
      if (!mounted) {
        return;
      }
      setState(() {
        _profile = profile;
        _loading = false;
      });
    } catch (error) {
      if (!mounted) {
        return;
      }
      setState(() {
        _error = error;
        _loading = false;
      });
    }
    await state.refreshUnread();
  }

  void _open(Widget screen) {
    Navigator.of(context).push(
      MaterialPageRoute<void>(builder: (_) => screen),
    );
  }

  Map<String, dynamic> _academic() {
    final profile = _profile;
    if (profile == null) {
      return const <String, dynamic>{};
    }
    final academic = profile['academic'];
    if (academic is Map) {
      return academic.map((key, value) => MapEntry(key.toString(), value));
    }
    final session = AppScope.read(context).session;
    return session?.profile ?? const <String, dynamic>{};
  }

  @override
  Widget build(BuildContext context) {
    final state = AppScope.of(context);
    final session = state.session;
    final academic = _academic();
    final fullName =
        (academic['full_name'] ?? session?.fullName ?? '').toString();
    final specialty =
        (academic['specialty'] ?? session?.specialty ?? '').toString();
    final levelLabel =
        (academic['level_label'] ?? session?.levelLabel ?? '').toString();
    final section = (academic['section'] ?? session?.section ?? '').toString();
    final group = (academic['group'] ?? session?.group ?? '').toString();

    return RefreshIndicator(
      onRefresh: _load,
      child: ListView(
        physics: const AlwaysScrollableScrollPhysics(),
        padding: const EdgeInsets.fromLTRB(14, 10, 14, 96),
        children: <Widget>[
          InfoBanner(
            icon: Icons.person_outline,
            title: fullName.isEmpty ? tr(context, 'Student', 'طالب') : fullName,
            lines: <String>[
              specialty,
              levelLabel,
              section,
              group.isEmpty
                  ? ''
                  : tr(
                      context,
                      'Group {value}',
                      'فوج {value}',
                      <String, Object?>{'value': group},
                    ),
            ],
          ),
          const SizedBox(height: 10),
          if (_loading)
            const Padding(
              padding: EdgeInsets.symmetric(vertical: 32),
              child: Center(child: CircularProgressIndicator()),
            )
          else if (_error != null && _profile == null)
            ErrorView(message: describeError(context, _error), onRetry: _load)
          else ...<Widget>[
            GridView(
              shrinkWrap: true,
              physics: const NeverScrollableScrollPhysics(),
              gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
                crossAxisCount: 2,
                crossAxisSpacing: 10,
                mainAxisSpacing: 10,
                childAspectRatio: 1,
              ),
              children: <Widget>[
                AppCard(
                  icon: Icons.qr_code_scanner,
                  title: tr(context, 'Attendance QR scanner', 'ماسح QR للحضور'),
                  subtitle: tr(
                    context,
                    'Scan Present with your camera',
                    'تسجيل Present بالكاميرا',
                  ),
                  onTap: () => _open(const StudentScanScreen()),
                ),
                AppCard(
                  icon: Icons.calendar_month_outlined,
                  title: tr(context, 'Timetable', 'الجدول الزمني'),
                  subtitle: 'CM / TD / TP / EMD',
                  onTap: () => _open(const StudentTimetableScreen()),
                ),
                AppCard(
                  icon: Icons.insights_outlined,
                  title: tr(context, 'Course grades', 'نقاط المواد'),
                  subtitle: tr(
                    context,
                    'TD • TP • exam • average',
                    'TD • TP • الامتحان • المعدل',
                  ),
                  onTap: () => _open(const StudentGradesScreen()),
                ),
                AppCard(
                  icon: Icons.event_busy_outlined,
                  title: tr(context, 'Absence counter', 'عداد الغيابات'),
                  subtitle: tr(
                    context,
                    'Justified and unjustified',
                    'مبرر وغير مبرر',
                  ),
                  onTap: () => _open(const StudentAbsencesScreen()),
                ),
                AppCard(
                  icon: Icons.assignment_outlined,
                  title: tr(context, 'Exam schedule', 'جدول الامتحانات'),
                  subtitle: tr(
                    context,
                    'Dates and rooms for EMD',
                    'تواريخ وقاعات EMD',
                  ),
                  onTap: () => _open(const StudentExamsScreen()),
                ),
                AppCard(
                  icon: Icons.folder_open_outlined,
                  title: tr(context, 'Resources', 'المراجع'),
                  subtitle: tr(
                    context,
                    'Course files and links',
                    'ملفات وروابط المواد',
                  ),
                  onTap: () => _open(const StudentResourcesScreen()),
                ),
              ],
            ),
            const SizedBox(height: 10),
            SectionCard(
              title: tr(context, 'Notes', 'ملاحظات'),
              child: Text(
                tr(
                  context,
                  'Attendance is recorded by scanning the QR code shown by the professor. You can download resources for your enrolled courses. Grades and exam schedules appear after the administration publishes them.',
                  'الحضور يُسجَّل بمسح رمز QR الذي يعرضه الأستاذ، '
                      'ويمكن تنزيل مراجع المواد المسجل فيها الطالب. '
                      'النقاط وجدول الامتحانات يظهران بعد نشرهما من الإدارة.',
                ),
                style: Theme.of(context).textTheme.bodySmall?.copyWith(
                      color: Theme.of(context).colorScheme.onSurfaceVariant,
                      height: 1.4,
                    ),
              ),
            ),
          ],
          const SizedBox(height: 10),
          Align(
            alignment: Alignment.centerLeft,
            child: TextButton.icon(
              onPressed: () => Navigator.of(context).push(
                MaterialPageRoute<void>(
                  builder: (_) => const NotificationsScreen(),
                ),
              ),
              icon: const Icon(Icons.notifications_none, size: 18),
              label: Text(
                session != null && session.isStudent
                    ? tr(context, 'View all notifications', 'عرض كل الإشعارات')
                    : tr(context, 'Notifications', 'الإشعارات'),
              ),
            ),
          ),
        ],
      ),
    );
  }
}
