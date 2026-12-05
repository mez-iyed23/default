import 'package:flutter_local_notifications/flutter_local_notifications.dart';

import '../models/app_notification.dart';
import '../models/professor_data.dart';

/// Notifications système Android (barre d'état) pour les nouvelles alertes.
class LocalNotifications {
  const LocalNotifications._();

  static final FlutterLocalNotificationsPlugin _plugin =
      FlutterLocalNotificationsPlugin();

  static const AndroidNotificationDetails _details = AndroidNotificationDetails(
    'r2_alerts',
    'تنبيهات R2 Pédagogie',
    channelDescription: 'الإشعارات والغياب وتنبيه كشف الغياب',
    importance: Importance.high,
    priority: Priority.high,
  );

  /// Initialise le canal et demande l'autorisation (Android 13+).
  static Future<void> init() async {
    const settings = InitializationSettings(
      android: AndroidInitializationSettings('ic_stat_r2'),
    );
    await _plugin.initialize(settings);
    final android = _plugin.resolvePlatformSpecificImplementation<
        AndroidFlutterLocalNotificationsPlugin>();
    await android?.requestNotificationsPermission();
    await android?.createNotificationChannel(
      const AndroidNotificationChannel(
        'r2_alerts',
        'تنبيهات R2 Pédagogie',
        description: 'الإشعارات والغياب وتنبيه كشف الغياب',
        importance: Importance.high,
      ),
    );
  }

  /// Affiche une notification système pour une alerte non lue.
  static Future<void> show(AppNotification notification) async {
    await _plugin.show(
      notification.id,
      notification.title.isEmpty ? 'R2 Pédagogie' : notification.title,
      notification.message,
      const NotificationDetails(android: _details),
    );
  }

  /// Alerte urgente de kachf el-ghiyab (15 minutes + 5 minutes).
  static Future<void> showDeadline(DeadlineAlert alert) async {
    await _plugin.show(
      100000 + alert.sessionId,
      'تنبيه كشف الغياب',
      alert.message,
      const NotificationDetails(android: _details),
    );
  }
}
