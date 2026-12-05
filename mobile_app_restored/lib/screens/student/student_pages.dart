import 'dart:io';

import 'package:material_ui/material_ui.dart';
import 'package:open_filex/open_filex.dart';
import 'package:path_provider/path_provider.dart';

import '../../core/app_scope.dart';
import '../../l10n/app_strings.dart';
import '../../models/student_data.dart';
import '../../theme.dart';
import '../../utils/dates.dart';
import '../../widgets/common.dart';

class _AsyncBody<T> extends StatelessWidget {
  const _AsyncBody({
    required this.future,
    required this.builder,
    required this.onRetry,
  });

  final Future<T> future;
  final Widget Function(BuildContext context, T data) builder;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    return FutureBuilder<T>(
      future: future,
      builder: (context, snapshot) {
        if (snapshot.connectionState == ConnectionState.waiting) {
          return const Center(child: CircularProgressIndicator());
        }
        if (snapshot.hasError) {
          return ErrorView(
            message: describeError(context, snapshot.error),
            onRetry: onRetry,
          );
        }
        final data = snapshot.data;
        if (data == null) {
          return const Center(child: CircularProgressIndicator());
        }
        return builder(context, data);
      },
    );
  }
}

// ---------------------------------------------------------------------------
// Notes (lecture seule)
// ---------------------------------------------------------------------------
class StudentGradesScreen extends StatefulWidget {
  const StudentGradesScreen({super.key});

  @override
  State<StudentGradesScreen> createState() => _StudentGradesScreenState();
}

class _StudentGradesScreenState extends State<StudentGradesScreen> {
  late Future<List<GradeRow>> _future;

  @override
  void initState() {
    super.initState();
    _future = _fetch();
  }

  Future<List<GradeRow>> _fetch() => AppScope.read(context).student.grades();

  void _reload() => setState(() => _future = _fetch());

  Widget _cell(String text, {int flex = 1, bool bold = false}) {
    return Expanded(
      flex: flex,
      child: Text(
        text,
        textAlign: TextAlign.center,
        maxLines: 1,
        overflow: TextOverflow.ellipsis,
        style: TextStyle(
          fontSize: 11.5,
          fontWeight: bold ? FontWeight.w800 : FontWeight.w500,
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Scaffold(
      appBar: AppBar(
        title: Text(tr(context, 'Course grades', 'نقاط المواد')),
      ),
      body: _AsyncBody<List<GradeRow>>(
        future: _future,
        onRetry: _reload,
        builder: (context, rows) {
          if (rows.isEmpty) {
            return EmptyState(
              icon: Icons.insights_outlined,
              title: tr(context, 'No grades available', 'لا توجد نقاط'),
              message: tr(
                context,
                'Grades will appear here after they are published by the administration.',
                'ستظهر النقاط هنا بعد نشرها من الإدارة.',
              ),
            );
          }
          return ListView(
            padding: const EdgeInsets.all(16),
            children: <Widget>[
              SectionCard(
                title: tr(
                    context, 'Grades table (out of 20)', 'جدول النقاط (من 20)'),
                trailing: StatusChip(
                  label: tr(context, 'Read only', 'للقراءة فقط'),
                  color: kCharcoal,
                  icon: Icons.lock_outline,
                ),
                child: Column(
                  children: <Widget>[
                    Row(
                      children: <Widget>[
                        _cell(tr(context, 'Course', 'المادة'),
                            flex: 3, bold: true),
                        _cell('TD', bold: true),
                        _cell('TP', bold: true),
                        _cell('Examen', bold: true),
                        _cell(tr(context, 'Average', 'المعدل'), bold: true),
                      ],
                    ),
                    const Divider(height: 16),
                    for (final row in rows)
                      Padding(
                        padding: const EdgeInsets.symmetric(vertical: 5),
                        child: Row(
                          children: <Widget>[
                            _cell(
                              '${row.moduleCode} — ${row.moduleName}',
                              flex: 3,
                            ),
                            _cell(row.td),
                            _cell(row.tp),
                            _cell(row.exam),
                            _cell(
                              row.average,
                              bold: row.average != '—',
                            ),
                          ],
                        ),
                      ),
                  ],
                ),
              ),
              const SizedBox(height: 10),
              Text(
                tr(
                  context,
                  'Grades are managed by the administration and cannot be changed in the app.',
                  'النقاط تُدار من طرف الإدارة فقط، ولا يمكن تعديلها من التطبيق.',
                ),
                style: theme.textTheme.bodySmall?.copyWith(
                  color: theme.colorScheme.onSurfaceVariant,
                ),
              ),
            ],
          );
        },
      ),
    );
  }
}

// ---------------------------------------------------------------------------
// Compteurs d'absences
// ---------------------------------------------------------------------------
class StudentAbsencesScreen extends StatefulWidget {
  const StudentAbsencesScreen({super.key});

  @override
  State<StudentAbsencesScreen> createState() => _StudentAbsencesScreenState();
}

class _StudentAbsencesScreenState extends State<StudentAbsencesScreen> {
  late Future<List<AbsenceRow>> _future;

  @override
  void initState() {
    super.initState();
    _future = _fetch();
  }

  Future<List<AbsenceRow>> _fetch() =>
      AppScope.read(context).student.absences();

  void _reload() => setState(() => _future = _fetch());

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Scaffold(
      appBar: AppBar(
        title: Text(tr(context, 'Absence counter', 'عداد الغيابات')),
      ),
      body: _AsyncBody<List<AbsenceRow>>(
        future: _future,
        onRetry: _reload,
        builder: (context, rows) {
          if (rows.isEmpty) {
            return EmptyState(
              icon: Icons.event_available_outlined,
              title: tr(context, 'No absences', 'لا توجد غيابات'),
              message: tr(
                context,
                'Absences will appear here after they are recorded by the professor.',
                'ستظهر الغيابات هنا بعد تسجيلها من الأستاذ.',
              ),
            );
          }
          return RefreshIndicator(
            onRefresh: () async => _reload(),
            child: ListView(
              physics: const AlwaysScrollableScrollPhysics(),
              padding: const EdgeInsets.all(16),
              children: <Widget>[
                for (final row in rows)
                  Container(
                    margin: const EdgeInsets.only(bottom: 10),
                    padding: const EdgeInsets.all(12),
                    decoration: BoxDecoration(
                      color: surfaceCard(context),
                      borderRadius: BorderRadius.circular(16),
                      border: Border.all(
                        color: row.excluded
                            ? kDanger.withValues(alpha: 0.6)
                            : theme.colorScheme.outlineVariant,
                      ),
                    ),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: <Widget>[
                        Row(
                          children: <Widget>[
                            Expanded(
                              child: Text(
                                row.moduleCode.isEmpty
                                    ? row.moduleName
                                    : '${row.moduleCode} — ${row.moduleName}',
                                maxLines: 1,
                                overflow: TextOverflow.ellipsis,
                                style: const TextStyle(
                                  fontWeight: FontWeight.w800,
                                  fontSize: 13,
                                ),
                              ),
                            ),
                            if (row.excluded)
                              StatusChip(
                                label: tr(context, 'Excluded', 'إقصاء'),
                                color: kDanger,
                                icon: Icons.block,
                              )
                            else if (row.atRisk)
                              StatusChip(
                                label: tr(
                                  context,
                                  'At risk of exclusion',
                                  'خطر الإقصاء',
                                ),
                                color: kAmber,
                                icon: Icons.warning_amber_rounded,
                              ),
                          ],
                        ),
                        const SizedBox(height: 8),
                        Wrap(
                          spacing: 6,
                          runSpacing: 6,
                          children: <Widget>[
                            StatusChip(
                              label: tr(
                                context,
                                'Justified: {value}',
                                'مبرر: {value}',
                                <String, Object?>{'value': row.justified},
                              ),
                              color: kEmerald,
                              icon: Icons.check,
                            ),
                            StatusChip(
                              label: tr(
                                context,
                                'Unjustified: {value}',
                                'غير مبرر: {value}',
                                <String, Object?>{'value': row.unjustified},
                              ),
                              color: kDanger,
                              icon: Icons.close,
                            ),
                            if (row.pending > 0)
                              StatusChip(
                                label: tr(
                                  context,
                                  'Under review: {value}',
                                  'قيد المراجعة: {value}',
                                  <String, Object?>{'value': row.pending},
                                ),
                                color: kAmber,
                              ),
                            StatusChip(
                              label: tr(
                                context,
                                'Sessions: {value}',
                                'الحصص: {value}',
                                <String, Object?>{
                                  'value': row.totalSessions,
                                },
                              ),
                              color: kCharcoal,
                            ),
                          ],
                        ),
                        if (row.atRisk) ...<Widget>[
                          const SizedBox(height: 6),
                          Text(
                            row.exclusionLabel.isEmpty
                                ? tr(
                                    context,
                                    'At risk of exclusion: {count}/{threshold} absences',
                                    'مهدد بالإقصاء: {count}/{threshold} غيابات',
                                    <String, Object?>{
                                      'count': row.unjustified,
                                      'threshold': row.threshold,
                                    },
                                  )
                                : row.exclusionLabel,
                            style: const TextStyle(
                              color: kDanger,
                              fontSize: 11.5,
                              fontWeight: FontWeight.w700,
                            ),
                          ),
                        ],
                      ],
                    ),
                  ),
                Text(
                  tr(
                    context,
                    'Exclusion threshold: {value} unjustified absences.',
                    'حد الإقصاء: {value} غيابات غير مبررة.',
                    <String, Object?>{'value': rows.first.threshold},
                  ),
                  style: theme.textTheme.bodySmall?.copyWith(
                    color: theme.colorScheme.onSurfaceVariant,
                  ),
                ),
              ],
            ),
          );
        },
      ),
    );
  }
}

// ---------------------------------------------------------------------------
// Examens (EMD)
// ---------------------------------------------------------------------------
class StudentExamsScreen extends StatefulWidget {
  const StudentExamsScreen({super.key});

  @override
  State<StudentExamsScreen> createState() => _StudentExamsScreenState();
}

class _StudentExamsScreenState extends State<StudentExamsScreen> {
  late Future<List<ExamRow>> _future;

  @override
  void initState() {
    super.initState();
    _future = _fetch();
  }

  Future<List<ExamRow>> _fetch() => AppScope.read(context).student.exams();

  void _reload() => setState(() => _future = _fetch());

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: Text(tr(context, 'Exam schedule', 'جدول الامتحانات')),
      ),
      body: _AsyncBody<List<ExamRow>>(
        future: _future,
        onRetry: _reload,
        builder: (context, rows) {
          if (rows.isEmpty) {
            return EmptyState(
              icon: Icons.assignment_outlined,
              title:
                  tr(context, 'No scheduled exams', 'لا توجد امتحانات مبرمجة'),
              message: tr(
                context,
                'EMD dates will appear here once they are scheduled.',
                'ستظهر مواعيد EMD هنا بمجرد برمجتها.',
              ),
            );
          }
          return ListView.separated(
            padding: const EdgeInsets.all(16),
            itemCount: rows.length,
            separatorBuilder: (_, __) => const SizedBox(height: 8),
            itemBuilder: (context, index) {
              final exam = rows[index];
              return SectionCard(
                child: Row(
                  children: <Widget>[
                    Container(
                      width: 44,
                      height: 44,
                      decoration: BoxDecoration(
                        color: kDanger.withValues(alpha: 0.12),
                        borderRadius: BorderRadius.circular(12),
                      ),
                      child: const Icon(Icons.assignment_outlined,
                          color: kDanger, size: 22),
                    ),
                    const SizedBox(width: 10),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: <Widget>[
                          Text(
                            exam.moduleName,
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                            style: const TextStyle(
                              fontWeight: FontWeight.w700,
                              fontSize: 13,
                            ),
                          ),
                          const SizedBox(height: 3),
                          Text(
                            <String>[
                              shortDay(exam.date),
                              '${exam.startTime} - ${exam.endTime}',
                              exam.roomCode.isEmpty ? '' : exam.roomCode,
                            ].where((part) => part.isNotEmpty).join(' • '),
                            style: TextStyle(
                              fontSize: 11.5,
                              color: Theme.of(context)
                                  .colorScheme
                                  .onSurfaceVariant,
                            ),
                          ),
                        ],
                      ),
                    ),
                    const StatusChip(label: 'EMD', color: kDanger),
                  ],
                ),
              );
            },
          );
        },
      ),
    );
  }
}

// ---------------------------------------------------------------------------
// Ressources
// ---------------------------------------------------------------------------
class StudentResourcesScreen extends StatefulWidget {
  const StudentResourcesScreen({super.key});

  @override
  State<StudentResourcesScreen> createState() => _StudentResourcesScreenState();
}

class _StudentResourcesScreenState extends State<StudentResourcesScreen> {
  late Future<List<ResourceRow>> _future;
  int? _downloadingResourceId;

  @override
  void initState() {
    super.initState();
    _future = _fetch();
  }

  Future<List<ResourceRow>> _fetch() =>
      AppScope.read(context).student.resources();

  void _reload() => setState(() => _future = _fetch());

  Future<void> _openResource(ResourceRow resource) async {
    setState(() => _downloadingResourceId = resource.id);
    try {
      final bytes =
          await AppScope.read(context).student.downloadResource(resource);
      final directory = await getTemporaryDirectory();
      final fileName =
          resource.fileName.trim().replaceAll(RegExp(r'[\\/:*?"<>|]'), '_');
      final extension =
          resource.extension.isEmpty ? '' : '.${resource.extension}';
      final safeFileName =
          fileName.isEmpty || fileName == '.' || fileName == '..'
              ? 'resource-${resource.id}$extension'
              : 'resource-${resource.id}-$fileName';
      final file = File(
        '${directory.path}${Platform.pathSeparator}$safeFileName',
      );
      await file.writeAsBytes(bytes, flush: true);

      final result = await OpenFilex.open(file.path);
      if (!mounted) {
        return;
      }
      if (result.type != ResultType.done) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text(
              result.message.isEmpty
                  ? tr(
                      context,
                      'Unable to open this file on the device.',
                      'تعذر فتح الملف على هذا الجهاز.',
                    )
                  : result.message,
            ),
          ),
        );
      }
    } catch (error) {
      if (!mounted) {
        return;
      }
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(describeError(context, error))),
      );
    } finally {
      if (mounted) {
        setState(() => _downloadingResourceId = null);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: Text(tr(context, 'Resources', 'المراجع'))),
      body: _AsyncBody<List<ResourceRow>>(
        future: _future,
        onRetry: _reload,
        builder: (context, rows) {
          if (rows.isEmpty) {
            return EmptyState(
              icon: Icons.folder_open_outlined,
              title: tr(context, 'No resources available', 'لا توجد مراجع'),
              message: tr(
                context,
                'Course files and links will appear here.',
                'ستظهر ملفات وروابط المواد هنا.',
              ),
            );
          }
          return ListView.separated(
            padding: const EdgeInsets.all(16),
            itemCount: rows.length,
            separatorBuilder: (_, __) => const SizedBox(height: 8),
            itemBuilder: (context, index) {
              final resource = rows[index];
              return SectionCard(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: <Widget>[
                    Row(
                      children: <Widget>[
                        const Icon(Icons.description_outlined,
                            size: 18, color: kEmerald),
                        const SizedBox(width: 8),
                        Expanded(
                          child: Text(
                            resource.title,
                            maxLines: 2,
                            overflow: TextOverflow.ellipsis,
                            style: const TextStyle(
                              fontWeight: FontWeight.w700,
                              fontSize: 13,
                            ),
                          ),
                        ),
                        if (resource.versionNumber > 0)
                          IconButton(
                            tooltip: tr(context, 'Open file', 'فتح الملف'),
                            onPressed: _downloadingResourceId == null
                                ? () => _openResource(resource)
                                : null,
                            icon: _downloadingResourceId == resource.id
                                ? const SizedBox(
                                    width: 18,
                                    height: 18,
                                    child: CircularProgressIndicator(
                                      strokeWidth: 2,
                                    ),
                                  )
                                : const Icon(Icons.download_outlined),
                          ),
                      ],
                    ),
                    if (resource.fileName.isNotEmpty) ...<Widget>[
                      const SizedBox(height: 3),
                      Text(
                        resource.fileName,
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: TextStyle(
                          fontSize: 10.5,
                          color: Theme.of(context).colorScheme.onSurfaceVariant,
                        ),
                      ),
                    ],
                    const SizedBox(height: 4),
                    Text(
                      <String>[
                        resource.category,
                        resource.moduleName,
                      ].where((part) => part.isNotEmpty).join(' • '),
                      style: TextStyle(
                        fontSize: 11.5,
                        color: Theme.of(context).colorScheme.onSurfaceVariant,
                      ),
                    ),
                  ],
                ),
              );
            },
          );
        },
      ),
    );
  }
}
