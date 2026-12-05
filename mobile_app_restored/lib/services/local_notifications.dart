import 'package:flutter_local_notifications/flutter_local_notifications.dart';

import '../models/app_notification.dart';
import '../models/professor_data.dart';

/// Notifications système Android (barre d'état) pour les nouvelles alertes.
class LocalNotifications {
  const LocalNotifications._();

  static final FlutterLocalNotificationsPlugin _plugin =
      FlutterLocalNotificationsPlugin();

  static String _languageCode = 'en';

  /// Initialise le canal et demande l'autorisation (Android 13+).
  static Future<void> init([String languageCode = 'en']) async {
    _languageCode = languageCode;
    const settings = InitializationSettings(
      android: AndroidInitializationSettings('ic_stat_r2'),
    );
    await _plugin.initialize(settings);
    final android = _plugin.resolvePlatformSpecificImplementation<
        AndroidFlutterLocalNotificationsPlugin>();
    await android?.requestNotificationsPermission();
    await android?.createNotificationChannel(_channel(languageCode));
  }

  static Future<void> setLanguageCode(String languageCode) async {
    _languageCode = languageCode;
    final android = _plugin.resolvePlatformSpecificImplementation<
        AndroidFlutterLocalNotificationsPlugin>();
    await android?.createNotificationChannel(_channel(languageCode));
  }

  /// Affiche une notification système pour une alerte non lue.
  static Future<void> show(AppNotification notification) async {
    await _plugin.show(
      notification.id,
      notification.title.isEmpty ? 'R2 Pédagogie' : notification.title,
      notification.message,
      NotificationDetails(android: _details),
    );
  }

  /// Alerte urgente de kachf el-ghiyab (15 minutes + 5 minutes).
  static Future<void> showDeadline(
    DeadlineAlert alert, {
    String? languageCode,
  }) async {
    final language = languageCode ?? _languageCode;
    await _plugin.show(
      100000 + alert.sessionId,
      switch (language) {
        'fr' => 'Alerte d’absence',
        'ar' => 'تنبيه كشف الغياب',
        _ => 'Absence alert',
      },
      alert.message,
      NotificationDetails(android: _details),
    );
  }

  static AndroidNotificationChannel _channel(String languageCode) {
    final french = languageCode == 'fr';
    final arabic = languageCode == 'ar';
    return AndroidNotificationChannel(
      'r2_alerts',
      french
          ? 'Notifications R2 Pédagogie'
          : arabic
              ? 'تنبيهات R2 Pédagogie'
              : 'R2 Pédagogie notifications',
      description: french
          ? 'Notifications, absences et alertes de présence'
          : arabic
              ? 'الإشعارات والغياب وتنبيه كشف الغياب'
              : 'Notifications, absences, and attendance alerts',
      importance: Importance.high,
    );
  }

  static AndroidNotificationDetails get _details {
    final channel = _channel(_languageCode);
    return AndroidNotificationDetails(
      channel.id,
      channel.name,
      channelDescription: channel.description,
      importance: Importance.high,
      priority: Priority.high,
    );
  }
}
