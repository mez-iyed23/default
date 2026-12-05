import 'package:material_ui/material_ui.dart';

import '../../core/app_scope.dart';
import '../../l10n/app_strings.dart';
import '../../widgets/common.dart';
import '../shared/account_screen.dart';
import '../shared/notifications_screen.dart';
import 'professor_home_screen.dart';
import '../../widgets/r2_logo.dart';

class ProfessorShell extends StatefulWidget {
  const ProfessorShell({super.key});

  @override
  State<ProfessorShell> createState() => _ProfessorShellState();
}

class _ProfessorShellState extends State<ProfessorShell> {
  int _index = 0;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) {
        AppScope.read(context).refreshUnread();
      }
    });
  }

  @override
  Widget build(BuildContext context) {
    final state = AppScope.of(context);
    return Scaffold(
      appBar: AppBar(
        title: Row(
          children: <Widget>[
            const R2Logo(size: 36),
            const SizedBox(width: 8),
            Text(
              tr(
                context,
                const <String>['Home', 'Notifications', 'Account'][_index],
                const <String>['الرئيسية', 'الإشعارات', 'الحساب'][_index],
              ),
            ),
          ],
        ),
        actions: const <Widget>[ThemeToggleButton()],
      ),
      body: IndexedStack(
        index: _index,
        children: const <Widget>[
          ProfessorHomeScreen(),
          NotificationsScreen(professor: true),
          AccountScreen(),
        ],
      ),
      bottomNavigationBar: FloatingNavBar(
        index: _index,
        onSelected: (value) => setState(() => _index = value),
        items: <NavItem>[
          NavItem(
            label: tr(context, 'Home', 'الرئيسية'),
            icon: Icons.home_outlined,
            selectedIcon: Icons.home,
          ),
          NavItem(
            label: tr(context, 'Notifications', 'الإشعارات'),
            icon: Icons.notifications_none,
            selectedIcon: Icons.notifications,
            badge: state.unread,
          ),
          NavItem(
            label: tr(context, 'Account', 'الحساب'),
            icon: Icons.person_outline,
            selectedIcon: Icons.person,
          ),
        ],
      ),
    );
  }
}
