import 'package:flutter/material.dart';

import '../app_state.dart';
import '../core/app_scope.dart';
import 'absences_screen.dart';
import 'notifications_screen.dart';
import 'scan_screen.dart';
import 'settings_screen.dart';
import 'sheets_screen.dart';
import 'timetable_screen.dart';

class HomeShell extends StatefulWidget {
  const HomeShell({super.key});

  @override
  State<HomeShell> createState() => _HomeShellState();
}

class _HomeShellState extends State<HomeShell> {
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

  List<_Tab> _tabsFor(AppState state) {
    final tabs = <_Tab>[
      _Tab(
        label: 'Emploi du temps',
        icon: Icons.calendar_month_outlined,
        selectedIcon: Icons.calendar_month,
        builder: (_) => const TimetableScreen(),
      ),
    ];
    if (state.isStudent) {
      tabs.add(
        _Tab(
          label: 'Scan',
          icon: Icons.qr_code_scanner,
          selectedIcon: Icons.qr_code_scanner,
          builder: (_) => const ScanScreen(),
        ),
      );
      tabs.add(
        _Tab(
          label: 'Absences',
          icon: Icons.event_busy_outlined,
          selectedIcon: Icons.event_busy,
          builder: (_) => const AbsencesScreen(),
        ),
      );
    }
    if (state.canManageSheets) {
      tabs.add(
        _Tab(
          label: 'Feuilles',
          icon: Icons.fact_check_outlined,
          selectedIcon: Icons.fact_check,
          builder: (_) => const SheetsScreen(),
        ),
      );
    }
    tabs.add(
      _Tab(
        label: 'Notifications',
        icon: Icons.notifications_outlined,
        selectedIcon: Icons.notifications,
        badge: state.unread,
        builder: (_) => const NotificationsScreen(),
      ),
    );
    return tabs;
  }

  @override
  Widget build(BuildContext context) {
    final state = AppScope.of(context);
    final tabs = _tabsFor(state);
    final index = _index.clamp(0, tabs.length - 1).toInt();
    final current = tabs[index];

    return Scaffold(
      appBar: AppBar(
        title: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(current.label),
            Text(
              state.displayName,
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: const TextStyle(fontSize: 12),
            ),
          ],
        ),
        actions: [
          IconButton(
            tooltip: 'Réglages',
            onPressed: () => Navigator.of(context).push(
              MaterialPageRoute<void>(builder: (_) => const SettingsScreen()),
            ),
            icon: const Icon(Icons.settings_outlined),
          ),
        ],
      ),
      body: current.builder(context),
      bottomNavigationBar: NavigationBar(
        selectedIndex: index,
        onDestinationSelected: (value) => setState(() => _index = value),
        destinations: <Widget>[
          for (final tab in tabs)
            NavigationDestination(
              icon: tab.badge > 0
                  ? Badge.count(count: tab.badge, child: Icon(tab.icon))
                  : Icon(tab.icon),
              selectedIcon: Icon(tab.selectedIcon),
              label: tab.label,
            ),
        ],
      ),
    );
  }
}

class _Tab {
  const _Tab({
    required this.label,
    required this.icon,
    required this.selectedIcon,
    required this.builder,
    this.badge = 0,
  });

  final String label;
  final IconData icon;
  final IconData selectedIcon;
  final WidgetBuilder builder;
  final int badge;
}
