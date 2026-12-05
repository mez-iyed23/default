/// Configuration réseau de l'application.
///
/// `10.0.2.2` est l'alias de la machine hôte vu depuis l'émulateur Android.
/// Sur un téléphone réel, utiliser l'IP LAN du PC (ex. `http://192.168.1.20:8000`).
library;

class AppConfig {
  const AppConfig._();

  static const String defaultBaseUrl = 'http://10.0.2.2:8000';

  /// Trim, ajoute le schéma si absent et retire les slash finaux.
  static String normalizeBaseUrl(String raw) {
    var value = raw.trim();
    if (value.isEmpty) {
      return defaultBaseUrl;
    }
    final lower = value.toLowerCase();
    if (!lower.startsWith('http://') && !lower.startsWith('https://')) {
      value = 'http://$value';
    }
    while (value.endsWith('/')) {
      value = value.substring(0, value.length - 1);
    }
    return value;
  }

  static bool isValidBaseUrl(String raw) {
    final uri = Uri.tryParse(normalizeBaseUrl(raw));
    if (uri == null || uri.host.isEmpty) {
      return false;
    }
    return uri.scheme == 'http' || uri.scheme == 'https';
  }
}
