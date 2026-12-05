import 'package:flutter/material.dart';

import '../../core/app_scope.dart';
import '../../widgets/common.dart';
import '../shared/account_screen.dart';
import '../shared/notifications_screen.dart';
import 'student_home_screen.dart';

const List<String> _titles = <String>['الرئيسية', 'الإشعارات', 'الحساب'];

class StudentShell extends StatefulWidget {
  const StudentShell({super.key});

  @override
  State<StudentShell> createState() => _StudentShellState();
}

class _StudentShellState extends State<StudentShell> {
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
        title: Text(_titles[_index]),
        actions: const <Widget>[ThemeToggleButton()],
      ),
      body: IndexedStack(
        index: _index,
        children: <Widget>[
          const StudentHomeScreen(),
          const NotificationsScreen(),
          const AccountScreen(),
        ],
      ),
      bottomNavigationBar: FloatingNavBar(
        index: _index,
        onSelected: (value) => setState(() => _index = value),
        items: <NavItem>[
          const NavItem(
            label: 'الرئيسية',
            icon: Icons.home_outlined,
            selectedIcon: Icons.home,
          ),
          NavItem(
            label: 'الإشعارات',
            icon: Icons.notifications_none,
            selectedIcon: Icons.notifications,
            badge: state.unread,
          ),
          const NavItem(
            label: 'الحساب',
            icon: Icons.person_outline,
            selectedIcon: Icons.person,
          ),
        ],
      ),
    );
  }
}
