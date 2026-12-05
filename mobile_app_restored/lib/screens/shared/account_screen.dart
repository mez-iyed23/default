import 'package:material_ui/material_ui.dart';

import '../../core/app_config.dart';
import '../../core/app_scope.dart';
import '../../l10n/app_strings.dart';
import '../../models/mobile_session.dart';
import '../../theme.dart';
import '../../widgets/common.dart';

class AccountScreen extends StatefulWidget {
  const AccountScreen({super.key});

  @override
  State<AccountScreen> createState() => _AccountScreenState();
}

class _AccountScreenState extends State<AccountScreen> {
  final TextEditingController _server = TextEditingController();
  bool _editing = false;
  bool _saving = false;
  bool _loadingProfessorProfile = false;
  Map<String, dynamic> _professorProfile = const <String, dynamic>{};
  Object? _professorProfileError;

  @override
  void initState() {
    super.initState();
    final state = AppScope.read(context);
    _server.text = state.store.baseUrl;
    if (state.session?.isProfessor == true) {
      _loadProfessorProfile();
    }
  }

  @override
  void dispose() {
    _server.dispose();
    super.dispose();
  }

  Future<void> _loadProfessorProfile() async {
    final state = AppScope.read(context);
    setState(() {
      _loadingProfessorProfile = true;
      _professorProfileError = null;
    });
    try {
      final schedule = await state.professor.schedule();
      if (!mounted) {
        return;
      }
      setState(() {
        _professorProfile = schedule.profile;
        _loadingProfessorProfile = false;
      });
    } catch (error) {
      if (!mounted) {
        return;
      }
      setState(() {
        _professorProfileError = error;
        _loadingProfessorProfile = false;
      });
    }
  }

  Future<void> _saveServer() async {
    if (!AppConfig.isValidBaseUrl(_server.text)) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
            content: Text(
          tr(
            context,
            'Invalid server address (example: http://192.168.1.20:8000).',
            'عنوان غير صالح (مثال: http://192.168.1.20:8000).',
          ),
        )),
      );
      return;
    }
    final state = AppScope.read(context);
    setState(() => _saving = true);
    await state.updateBaseUrl(_server.text);
    if (!mounted) {
      return;
    }
    setState(() {
      _saving = false;
      _editing = false;
      _server.text = state.store.baseUrl;
    });
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(
          tr(context, 'Server address saved.', 'تم حفظ عنوان الخادم.'),
        ),
      ),
    );
  }

  Future<void> _logout() async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: Text(tr(context, 'Log out', 'تسجيل الخروج')),
        content: Text(
          tr(
            context,
            'Do you want to log out of the app?',
            'هل تريد تسجيل الخروج من التطبيق؟',
          ),
        ),
        actions: <Widget>[
          TextButton(
            onPressed: () => Navigator.of(context).pop(false),
            child: Text(tr(context, 'Cancel', 'إلغاء')),
          ),
          FilledButton(
            onPressed: () => Navigator.of(context).pop(true),
            child: Text(tr(context, 'Exit', 'خروج')),
          ),
        ],
      ),
    );
    if (confirmed == true && mounted) {
      await AppScope.read(context).signOut();
    }
  }

  Widget _row(String label, String value) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 3),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          SizedBox(
            width: 96,
            child: Text(
              label,
              style: const TextStyle(
                color: Colors.white70,
                fontSize: 12,
              ),
            ),
          ),
          Expanded(
            child: Text(
              value.isEmpty ? '—' : value,
              style: const TextStyle(
                color: Colors.white,
                fontSize: 13,
                fontWeight: FontWeight.w700,
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _studentCard(MobileSession session) {
    return Container(
      padding: const EdgeInsets.all(18),
      decoration: BoxDecoration(
        gradient: kStudentCardGradient,
        borderRadius: BorderRadius.circular(22),
        boxShadow: <BoxShadow>[
          BoxShadow(
            color: kEmerald.withValues(alpha: 0.3),
            blurRadius: 18,
            offset: const Offset(0, 8),
          ),
        ],
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: <Widget>[
          Row(
            children: <Widget>[
              Container(
                width: 52,
                height: 52,
                decoration: BoxDecoration(
                  color: Colors.white.withValues(alpha: 0.18),
                  borderRadius: BorderRadius.circular(16),
                ),
                child: const Icon(
                  Icons.person_outline,
                  color: Colors.white,
                  size: 30,
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: <Widget>[
                    Text(
                      session.fullName,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: const TextStyle(
                        color: Colors.white,
                        fontSize: 17,
                        fontWeight: FontWeight.w800,
                      ),
                    ),
                    const SizedBox(height: 2),
                    Text(
                      tr(context, 'PROGRES — Student card',
                          'PROGRES — بطاقة الطالب'),
                      style: TextStyle(
                        color: Colors.white.withValues(alpha: 0.8),
                        fontSize: 11,
                        letterSpacing: 0.6,
                      ),
                    ),
                  ],
                ),
              ),
            ],
          ),
          const SizedBox(height: 14),
          _row(tr(context, 'Full name', 'الاسم الكامل'), session.fullName),
          _row(
            tr(context, 'Registration number', 'رقم التسجيل'),
            session.matricule,
          ),
          _row(tr(context, 'Specialty', 'الشعبة'), session.specialty),
          _row(tr(context, 'Level', 'المستوى'), session.levelLabel),
          _row(tr(context, 'Section', 'القسم'), session.section),
          _row(tr(context, 'Group', 'الفوج'), session.group),
          _row(tr(context, 'Academic year', 'السنة الجامعية'),
              session.academicYear),
        ],
      ),
    );
  }

  Widget _professorCard(MobileSession session) {
    final fullName =
        (_professorProfile['full_name'] ?? session.fullName).toString();
    final rank = (_professorProfile['rank'] ?? session.rank).toString();
    final department =
        (_professorProfile['department'] ?? session.department).toString();
    final subtitle = <String>[rank, department]
        .where((value) => value.isNotEmpty)
        .join(' • ');
    final rawModules = _professorProfile['assigned_modules'];
    final modules = rawModules is List
        ? rawModules
            .whereType<Map>()
            .map((item) => Map<String, dynamic>.from(item))
            .toList()
        : session.assignedModules;
    return SectionCard(
      title: tr(context, 'Professor card', 'بطاقة الأستاذ'),
      trailing: _loadingProfessorProfile
          ? const SizedBox(
              width: 18,
              height: 18,
              child: CircularProgressIndicator(strokeWidth: 2),
            )
          : IconButton(
              tooltip: tr(
                context,
                'Refresh professor details',
                'تحديث بيانات الأستاذ',
              ),
              onPressed: _loadProfessorProfile,
              icon: const Icon(Icons.refresh, size: 18),
            ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: <Widget>[
          Row(
            children: <Widget>[
              Container(
                width: 48,
                height: 48,
                decoration: BoxDecoration(
                  color: kEmerald.withValues(alpha: 0.12),
                  borderRadius: BorderRadius.circular(14),
                ),
                child: const Icon(Icons.co_present_outlined, color: kEmerald),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: <Widget>[
                    Text(
                      fullName,
                      style: const TextStyle(
                        fontSize: 16,
                        fontWeight: FontWeight.w800,
                      ),
                    ),
                    const SizedBox(height: 2),
                    Text(
                      subtitle,
                      style: TextStyle(
                        fontSize: 12,
                        color: Theme.of(context).colorScheme.onSurfaceVariant,
                      ),
                    ),
                    Text(
                      session.matricule,
                      style: TextStyle(
                        fontSize: 11,
                        color: Theme.of(context).colorScheme.onSurfaceVariant,
                      ),
                    ),
                  ],
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          Text(
            tr(context, 'Assigned courses', 'الوحدات المكلّف بها'),
            style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w800),
          ),
          const SizedBox(height: 6),
          if (modules.isEmpty && _loadingProfessorProfile)
            Text(
              tr(
                context,
                'Loading assigned courses…',
                'جارٍ تحميل الوحدات المكلّف بها…',
              ),
              style: TextStyle(
                fontSize: 12,
                color: Theme.of(context).colorScheme.onSurfaceVariant,
              ),
            )
          else if (modules.isEmpty)
            Text(
              tr(context, 'No assigned courses.', 'لا توجد وحدات مكلّف بها.'),
              style: TextStyle(
                fontSize: 12,
                color: Theme.of(context).colorScheme.onSurfaceVariant,
              ),
            ),
          for (final module in modules)
            Padding(
              padding: const EdgeInsets.symmetric(vertical: 3),
              child: Row(
                children: <Widget>[
                  const Icon(Icons.menu_book_outlined,
                      size: 16, color: kEmerald),
                  const SizedBox(width: 6),
                  Expanded(
                    child: Text(
                      '${module['code']} — ${module['name']}',
                      style: const TextStyle(
                        fontSize: 12,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                  ),
                  Text(
                    (module['section'] ?? '').toString(),
                    style: TextStyle(
                      fontSize: 11,
                      color: Theme.of(context).colorScheme.onSurfaceVariant,
                    ),
                  ),
                  if (_professorProfileError != null) ...<Widget>[
                    const SizedBox(height: 8),
                    Text(
                      tr(
                        context,
                        'Unable to load course details: {error}',
                        'تعذر تحميل بيانات الوحدات: {error}',
                        <String, Object?>{
                          'error':
                              describeError(context, _professorProfileError),
                        },
                      ),
                      style: const TextStyle(color: kDanger, fontSize: 11),
                    ),
                  ],
                ],
              ),
            ),
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final state = AppScope.of(context);
    final session = state.session;
    if (session == null) {
      return const SizedBox.shrink();
    }
    return ListView(
      padding: const EdgeInsets.fromLTRB(16, 12, 16, 110),
      children: <Widget>[
        SectionCard(
          title: tr(context, 'Language settings', 'اللغة'),
          child: const LanguagePicker(),
        ),
        const SizedBox(height: 12),
        if (session.isStudent)
          _studentCard(session)
        else
          _professorCard(session),
        const SizedBox(height: 12),
        SectionCard(
          title: tr(
            context,
            'Server URL (IP:Port)',
            'عنوان الخادم (IP:Port)',
          ),
          trailing: IconButton(
            tooltip: _editing
                ? tr(context, 'Cancel', 'إلغاء')
                : tr(context, 'Edit', 'تعديل'),
            onPressed: () => setState(() {
              _editing = !_editing;
              _server.text = state.store.baseUrl;
            }),
            icon: Icon(_editing ? Icons.close : Icons.edit_outlined, size: 18),
          ),
          child: !_editing
              ? Row(
                  children: <Widget>[
                    const Icon(Icons.dns_outlined, size: 16, color: kEmerald),
                    const SizedBox(width: 6),
                    Expanded(
                      child: Text(
                        state.store.baseUrl,
                        style: const TextStyle(fontSize: 12),
                      ),
                    ),
                  ],
                )
              : Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: <Widget>[
                    TextField(
                      controller: _server,
                      keyboardType: TextInputType.url,
                      autocorrect: false,
                      decoration: InputDecoration(
                        labelText:
                            tr(context, 'Server address', 'عنوان الخادم'),
                        hintText: 'http://10.0.2.2:8000',
                      ),
                    ),
                    const SizedBox(height: 8),
                    FilledButton(
                      onPressed: _saving ? null : _saveServer,
                      child: Text(
                        _saving
                            ? tr(context, 'Saving…', 'جارٍ الحفظ…')
                            : tr(context, 'Save address', 'حفظ العنوان'),
                      ),
                    ),
                  ],
                ),
        ),
        const SizedBox(height: 12),
        OutlinedButton.icon(
          onPressed: _logout,
          icon: const Icon(Icons.logout),
          label: Text(tr(context, 'Log out', 'تسجيل الخروج')),
          style: OutlinedButton.styleFrom(
            foregroundColor: kDanger,
            side: const BorderSide(color: kDanger),
          ),
        ),
        const SizedBox(height: 8),
        Text(
          tr(context, 'Version 1.0.0 — R2 Pédagogie',
              'الإصدار 1.0.0 — R2 Pédagogie'),
          textAlign: TextAlign.center,
          style: Theme.of(context).textTheme.labelSmall,
        ),
      ],
    );
  }
}
