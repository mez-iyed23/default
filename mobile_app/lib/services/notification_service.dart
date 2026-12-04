import '../core/api_client.dart';
import '../models/app_notification.dart';
import '../utils/json_utils.dart';

/// Boîte de réception de l'utilisateur connecté.
class NotificationService {
  NotificationService(this.api);

  final ApiClient api;

  /// `GET /api/v1/notifications/` (éventuellement `?is_read=false`).
  Future<List<AppNotification>> list({bool unreadOnly = false}) async {
    final data = await api.get(
      '/api/v1/notifications/',
      query: unreadOnly ? <String, String>{'is_read': 'false'} : null,
    );
    return asList(data)
        .map((item) => AppNotification.fromJson(asStringMap(item)))
        .toList();
  }

  /// `GET /api/v1/notifications/unread-count/`
  Future<int> unreadCount() async {
    final data = asStringMap(
      await api.get('/api/v1/notifications/unread-count/'),
    );
    return asInt(data['unread']);
  }

  /// `POST /api/v1/notifications/{id}/read/`
  Future<AppNotification> markRead(int id) async {
    final data = await api.post('/api/v1/notifications/$id/read/');
    return AppNotification.fromJson(asStringMap(data));
  }

  /// `POST /api/v1/notifications/read-all/`
  Future<void> markAllRead() async {
    await api.post('/api/v1/notifications/read-all/');
  }
}
