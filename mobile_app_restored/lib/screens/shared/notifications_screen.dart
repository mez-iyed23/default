import 'dart:async';

import 'package:material_ui/material_ui.dart';

import '../../core/app_scope.dart';
import '../../l10n/app_strings.dart';
import '../../models/app_notification.dart';
import '../../models/professor_data.dart';
import '../../services/local_notifications.dart';
import '../../theme.dart';
import '../../utils/dates.dart';
import '../../widgets/common.dart';

class NotificationsScreen extends StatefulWidget {
  const NotificationsScreen({super.key, this.professor = false});

  final bool professor;

  @override
  State<NotificationsScreen> createState() => _NotificationsScreenState();
}

class _NotificationsScreenState extends State<NotificationsScreen> {
  List<AppNotification>? _items;
  List<DeadlineAlert> _deadlines = const <DeadlineAlert>[];
  Object? _error;
  bool _loading = true;
  bool _markingAll = false;
  int _tick = 0;
  Timer? _timer;
  final Set<int> _shownAlerts = <int>{};
  final Set<int> _shownNotifications = <int>{};

  @override
  void initState() {
    super.initState();
    _load();
    _timer = Timer.periodic(const Duration(seconds: 1), (_) {
      if (mounted) {
        setState(() => _tick++);
      }
    });
  }

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }

  Future<void> _load() async {
    final state = AppScope.read(context);
    setState(() {
      _loading = _items == null;
      _error = null;
    });
    try {
      final feed = await state.notifications.list();
      if (!mounted) {
        return;
      }
      setState(() {
        _items = feed.items;
        _loading = false;
      });
      await state.refreshUnread();
      for (final item in feed.items) {
        if (!item.isRead && _shownNotifications.add(item.id)) {
          await LocalNotifications.show(item);
        }
      }
    } catch (error) {
      if (!mounted) {
        return;
      }
      setState(() {
        _error = error;
        _loading = false;
      });
    }
    if (!widget.professor) {
      return;
    }
    try {
      final alerts = await state.professor.deadlines();
      if (!mounted) {
        return;
      }
      setState(() {
        _deadlines = alerts;
        _tick = 0;
      });
      for (final alert in alerts) {
        if (_shownAlerts.add(alert.sessionId)) {
          await LocalNotifications.showDeadline(alert);
        }
      }
    } catch (_) {
      // Le bandeau reste vide si le serveur est indisponible.
    }
  }

  Future<void> _markRead(AppNotification item) async {
    if (item.isRead) {
      return;
    }
    final state = AppScope.read(context);
    try {
      await state.notifications.markRead(item.id);
      if (!mounted) {
        return;
      }
      setState(() {
        final items = _items;
        if (items == null) {
          return;
        }
        final index = items.indexWhere((element) => element.id == item.id);
        if (index >= 0) {
          items[index] = item.copyWith(isRead: true);
        }
      });
      await state.refreshUnread();
    } catch (error) {
      if (!mounted) {
        return;
      }
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(describeError(context, error))),
      );
    }
  }

  Future<void> _markAll() async {
    final state = AppScope.read(context);
    setState(() => _markingAll = true);
    try {
      await state.notifications.markAllRead();
      if (!mounted) {
        return;
      }
      setState(() {
        final items = _items;
        if (items == null) {
          return;
        }
        for (var index = 0; index < items.length; index++) {
          items[index] = items[index].copyWith(isRead: true);
        }
      });
      await state.refreshUnread();
    } catch (error) {
      if (!mounted) {
        return;
      }
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(describeError(context, error))),
      );
    } finally {
      if (mounted) {
        setState(() => _markingAll = false);
      }
    }
  }

  Widget _deadlineBanner(DeadlineAlert alert) {
    final remaining = alert.isOverdue
        ? 0
        : (alert.graceRemainingSeconds - _tick).clamp(0, 3600).toInt();
    return Container(
      margin: const EdgeInsets.only(bottom: 10),
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: kDanger,
        borderRadius: BorderRadius.circular(16),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          Row(
            children: <Widget>[
              const Icon(Icons.timer_outlined, color: Colors.white, size: 20),
              const SizedBox(width: 8),
              Expanded(
                child: Text(
                  alert.isOverdue
                      ? tr(
                          context,
                          'Expired: {module}',
                          'فائت: {module}',
                          <String, Object?>{'module': alert.moduleLabel},
                        )
                      : tr(
                          context,
                          'Urgent alert: {module} — {group}',
                          'تنبيه عاجل: {module} — {group}',
                          <String, Object?>{
                            'module': alert.moduleLabel,
                            'group': alert.groupLabel,
                          },
                        ),
                  style: const TextStyle(
                    color: Colors.white,
                    fontWeight: FontWeight.w800,
                    fontSize: 13,
                  ),
                ),
              ),
              Text(
                countdown(remaining),
                style: const TextStyle(
                  color: Colors.white,
                  fontWeight: FontWeight.w900,
                  fontSize: 15,
                ),
              ),
            ],
          ),
          const SizedBox(height: 6),
          Text(
            alert.message,
            style: TextStyle(
              color: Colors.white.withValues(alpha: 0.92),
              fontSize: 11.5,
              height: 1.3,
            ),
          ),
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final items = _items;
    final unread = items?.where((item) => !item.isRead).length ?? 0;

    return RefreshIndicator(
      onRefresh: _load,
      child: Builder(
        builder: (context) {
          if (_loading) {
            return const Center(child: CircularProgressIndicator());
          }
          if (_error != null && items == null) {
            return ListView(
              physics: const AlwaysScrollableScrollPhysics(),
              children: <Widget>[
                const SizedBox(height: 40),
                ErrorView(
                    message: describeError(context, _error), onRetry: _load),
              ],
            );
          }
          final rows = items ?? const <AppNotification>[];
          return ListView.separated(
            physics: const AlwaysScrollableScrollPhysics(),
            padding: const EdgeInsets.fromLTRB(16, 12, 16, 110),
            itemCount: rows.length + 1 + _deadlines.length,
            separatorBuilder: (_, __) => const SizedBox(height: 8),
            itemBuilder: (context, index) {
              if (index < _deadlines.length) {
                return _deadlineBanner(_deadlines[index]);
              }
              if (index == _deadlines.length) {
                return Padding(
                  padding: const EdgeInsets.only(bottom: 4),
                  child: Row(
                    children: <Widget>[
                      Expanded(
                        child: Text(
                          unread == 0
                              ? tr(
                                  context,
                                  'All notifications are read',
                                  'كل الإشعارات مقروءة',
                                )
                              : tr(
                                  context,
                                  '{value} unread',
                                  '{value} غير مقروء',
                                  <String, Object?>{'value': unread},
                                ),
                          style: Theme.of(context)
                              .textTheme
                              .titleSmall
                              ?.copyWith(fontWeight: FontWeight.w800),
                        ),
                      ),
                      if (unread > 0)
                        TextButton(
                          onPressed: _markingAll ? null : _markAll,
                          child: Text(
                            _markingAll
                                ? tr(context, 'Sending…', 'جارٍ…')
                                : tr(
                                    context,
                                    'Mark all as read',
                                    'تحديد الكل كمقروء',
                                  ),
                          ),
                        ),
                    ],
                  ),
                );
              }
              if (rows.isEmpty) {
                return EmptyState(
                  icon: Icons.notifications_none,
                  title: tr(context, 'No notifications', 'لا توجد إشعارات'),
                  message: tr(
                    context,
                    'Timetable, absence, and group announcements will appear here.',
                    'ستصل هنا تنبيهات الجدول والغياب وإعلانات الفوج.',
                  ),
                );
              }
              final item = rows[index - _deadlines.length - 1];
              return _NotificationCard(
                notification: item,
                onTap: () => _markRead(item),
              );
            },
          );
        },
      ),
    );
  }
}

class _NotificationCard extends StatelessWidget {
  const _NotificationCard({required this.notification, required this.onTap});

  final AppNotification notification;
  final VoidCallback onTap;

  Color _levelColor(ColorScheme scheme) {
    switch (notification.level.toLowerCase()) {
      case 'error':
        return scheme.error;
      case 'warning':
        return kAmber;
      case 'success':
        return kEmerald;
      default:
        return scheme.primary;
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    final color = _levelColor(scheme);
    final unread = !notification.isRead;

    return InkWell(
      borderRadius: BorderRadius.circular(16),
      onTap: onTap,
      child: Container(
        padding: const EdgeInsets.all(12),
        decoration: BoxDecoration(
          color:
              unread ? kEmerald.withValues(alpha: 0.08) : surfaceCard(context),
          borderRadius: BorderRadius.circular(16),
          border: Border.all(
            color:
                unread ? color.withValues(alpha: 0.4) : scheme.outlineVariant,
          ),
        ),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: <Widget>[
            Container(
              width: 9,
              height: 9,
              margin: const EdgeInsets.only(top: 6),
              decoration: BoxDecoration(
                color: unread ? color : Colors.transparent,
                shape: BoxShape.circle,
              ),
            ),
            const SizedBox(width: 10),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: <Widget>[
                  Text(
                    notification.title,
                    style: theme.textTheme.titleSmall?.copyWith(
                      fontWeight: unread ? FontWeight.w800 : FontWeight.w500,
                    ),
                  ),
                  if (notification.message.isNotEmpty) ...<Widget>[
                    const SizedBox(height: 4),
                    Text(
                      notification.message,
                      style: theme.textTheme.bodySmall?.copyWith(
                        color: scheme.onSurfaceVariant,
                      ),
                    ),
                  ],
                  const SizedBox(height: 6),
                  Text(
                    <String>[
                      if (notification.category.isNotEmpty)
                        notification.category,
                      if (notification.createdAt != null)
                        shortDateTime(notification.createdAt),
                    ].join(' • '),
                    style: theme.textTheme.labelSmall?.copyWith(
                      color: scheme.onSurfaceVariant,
                    ),
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}
