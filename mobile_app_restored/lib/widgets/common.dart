import 'package:material_ui/material_ui.dart';

import '../core/api_exception.dart';
import '../core/app_scope.dart';
import '../l10n/app_strings.dart';
import '../services/local_notifications.dart';
import '../theme.dart';

/// Entrée de la barre de navigation flottante.
class NavItem {
  const NavItem({
    required this.label,
    required this.icon,
    required this.selectedIcon,
    this.badge = 0,
  });

  final String label;
  final IconData icon;
  final IconData selectedIcon;
  final int badge;
}

/// Barre inférieure flottante sombre (charbon) à trois onglets.
class FloatingNavBar extends StatelessWidget {
  const FloatingNavBar({
    super.key,
    required this.index,
    required this.items,
    required this.onSelected,
  });

  final int index;
  final List<NavItem> items;
  final ValueChanged<int> onSelected;

  @override
  Widget build(BuildContext context) {
    return SafeArea(
      top: false,
      child: Container(
        margin: const EdgeInsets.fromLTRB(14, 0, 14, 12),
        padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 8),
        decoration: BoxDecoration(
          color: kCharcoal,
          borderRadius: BorderRadius.circular(26),
          boxShadow: <BoxShadow>[
            BoxShadow(
              color: Colors.black.withValues(alpha: 0.22),
              blurRadius: 18,
              offset: const Offset(0, 8),
            ),
          ],
        ),
        child: Row(
          children: <Widget>[
            for (var position = 0; position < items.length; position++)
              Expanded(
                child: _NavButton(
                  item: items[position],
                  selected: position == index,
                  onTap: () => onSelected(position),
                ),
              ),
          ],
        ),
      ),
    );
  }
}

class _NavButton extends StatelessWidget {
  const _NavButton({
    required this.item,
    required this.selected,
    required this.onTap,
  });

  final NavItem item;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final icon = Icon(
      selected ? item.selectedIcon : item.icon,
      size: 22,
      color: selected ? Colors.white : const Color(0xFFB8C1CC),
    );
    return InkWell(
      borderRadius: BorderRadius.circular(20),
      onTap: onTap,
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 4),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: <Widget>[
            Stack(
              clipBehavior: Clip.none,
              children: <Widget>[
                AnimatedContainer(
                  duration: const Duration(milliseconds: 200),
                  padding: const EdgeInsets.symmetric(
                    horizontal: 16,
                    vertical: 5,
                  ),
                  decoration: BoxDecoration(
                    color: selected ? kEmerald : Colors.transparent,
                    borderRadius: BorderRadius.circular(16),
                  ),
                  child: icon,
                ),
                if (item.badge > 0)
                  Positioned(
                    right: -2,
                    top: -4,
                    child: Container(
                      padding: const EdgeInsets.symmetric(
                        horizontal: 5,
                        vertical: 1,
                      ),
                      decoration: BoxDecoration(
                        color: kDanger,
                        borderRadius: BorderRadius.circular(10),
                      ),
                      child: Text(
                        item.badge > 9 ? '9+' : '${item.badge}',
                        style: const TextStyle(
                          color: Colors.white,
                          fontSize: 10,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                    ),
                  ),
              ],
            ),
            const SizedBox(height: 4),
            Text(
              item.label,
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: TextStyle(
                color: selected ? Colors.white : const Color(0xFFB8C1CC),
                fontSize: 11,
                fontWeight: selected ? FontWeight.w700 : FontWeight.w500,
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// Carte émeraude de la grille principale (blanc sur émeraude).
class AppCard extends StatelessWidget {
  const AppCard({
    super.key,
    required this.icon,
    required this.title,
    required this.subtitle,
    required this.onTap,
    this.badge = 0,
  });

  final IconData icon;
  final String title;
  final String subtitle;
  final VoidCallback onTap;
  final int badge;

  @override
  Widget build(BuildContext context) {
    return Material(
      color: Colors.transparent,
      child: InkWell(
        borderRadius: BorderRadius.circular(16),
        onTap: onTap,
        child: Ink(
          padding: const EdgeInsets.all(12),
          decoration: BoxDecoration(
            gradient: kStudentCardGradient,
            borderRadius: BorderRadius.circular(16),
            boxShadow: <BoxShadow>[
              BoxShadow(
                color: kEmerald.withValues(alpha: 0.28),
                blurRadius: 10,
                offset: const Offset(0, 4),
              ),
            ],
          ),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: <Widget>[
              Row(
                children: <Widget>[
                  Container(
                    width: 34,
                    height: 34,
                    decoration: BoxDecoration(
                      color: Colors.white.withValues(alpha: 0.18),
                      borderRadius: BorderRadius.circular(10),
                    ),
                    child: Icon(icon, color: Colors.white, size: 19),
                  ),
                  const Spacer(),
                  if (badge > 0)
                    Container(
                      padding: const EdgeInsets.symmetric(
                        horizontal: 7,
                        vertical: 2,
                      ),
                      decoration: BoxDecoration(
                        color: kDanger,
                        borderRadius: BorderRadius.circular(10),
                      ),
                      child: Text(
                        '$badge',
                        style: const TextStyle(
                          color: Colors.white,
                          fontSize: 11,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                    ),
                ],
              ),
              const Spacer(),
              Text(
                title,
                maxLines: 2,
                overflow: TextOverflow.ellipsis,
                style: const TextStyle(
                  color: Colors.white,
                  fontSize: 14,
                  fontWeight: FontWeight.w800,
                  height: 1.25,
                ),
              ),
              const SizedBox(height: 3),
              Text(
                subtitle,
                maxLines: 2,
                overflow: TextOverflow.ellipsis,
                style: TextStyle(
                  color: Colors.white.withValues(alpha: 0.82),
                  fontSize: 11,
                  height: 1.2,
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

/// Carte standard sur la surface du thème.
class SectionCard extends StatelessWidget {
  const SectionCard({
    super.key,
    required this.child,
    this.title,
    this.trailing,
    this.padding = const EdgeInsets.all(12),
  });

  final Widget child;
  final String? title;
  final Widget? trailing;
  final EdgeInsets padding;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Container(
      padding: padding,
      decoration: BoxDecoration(
        color: surfaceCard(context),
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: theme.colorScheme.outlineVariant),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: <Widget>[
          if (title != null) ...<Widget>[
            Row(
              children: <Widget>[
                Expanded(
                  child: Text(
                    title!,
                    style: theme.textTheme.titleSmall
                        ?.copyWith(fontWeight: FontWeight.w800),
                  ),
                ),
                if (trailing != null) trailing!,
              ],
            ),
            const SizedBox(height: 8),
          ],
          child,
        ],
      ),
    );
  }
}

/// Badge de statut coloré (Présent / Absent / risque d'exclusion).
class StatusChip extends StatelessWidget {
  const StatusChip({
    super.key,
    required this.label,
    required this.color,
    this.icon,
  });

  final String label;
  final Color color;
  final IconData? icon;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.12),
        borderRadius: BorderRadius.circular(10),
        border: Border.all(color: color.withValues(alpha: 0.45)),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: <Widget>[
          if (icon != null) ...<Widget>[
            Icon(icon, size: 12, color: color),
            const SizedBox(width: 4),
          ],
          Text(
            label,
            style: TextStyle(
              color: color,
              fontSize: 11,
              fontWeight: FontWeight.w700,
            ),
          ),
        ],
      ),
    );
  }
}

/// Ensemble vide avec icône.
class EmptyState extends StatelessWidget {
  const EmptyState({
    super.key,
    required this.icon,
    required this.title,
    required this.message,
  });

  final IconData icon;
  final String title;
  final String message;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(28),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: <Widget>[
            Icon(icon, size: 52, color: kEmerald.withValues(alpha: 0.6)),
            const SizedBox(height: 12),
            Text(
              title,
              textAlign: TextAlign.center,
              style: theme.textTheme.titleMedium
                  ?.copyWith(fontWeight: FontWeight.w700),
            ),
            const SizedBox(height: 6),
            Text(
              message,
              textAlign: TextAlign.center,
              style: theme.textTheme.bodySmall
                  ?.copyWith(color: theme.colorScheme.onSurfaceVariant),
            ),
          ],
        ),
      ),
    );
  }
}

/// Erreur avec bouton de réessai.
class ErrorView extends StatelessWidget {
  const ErrorView({super.key, required this.message, required this.onRetry});

  final String message;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: <Widget>[
            Icon(Icons.cloud_off_outlined,
                size: 46, color: theme.colorScheme.error),
            const SizedBox(height: 12),
            Text(
              message,
              textAlign: TextAlign.center,
              style: theme.textTheme.bodyMedium,
            ),
            const SizedBox(height: 14),
            OutlinedButton.icon(
              onPressed: onRetry,
              icon: const Icon(Icons.refresh),
              label: Text(tr(context, 'Try again', 'إعادة المحاولة')),
            ),
          ],
        ),
      ),
    );
  }
}

/// Message lisible d'une erreur quelconque.
String describeError(BuildContext context, Object? error) {
  if (error is ApiException) {
    const knownMessages = <String, String>{
      'استجابة الملف غير صالحة.': 'Invalid file response.',
      'الخادم لا يستجيب. تحقق من عنوان الخادم في الإعدادات.':
          'The server is not responding. Check the server address in settings.',
      'استغرق تجهيز استجابة الخادم وقتاً طويلاً.':
          'The server took too long to prepare a response.',
      'تعذر الاتصال بالخادم. تحقق من عنوان الخادم وشبكة Wi-Fi.':
          'Could not connect to the server. Check the server address and Wi-Fi network.',
      'رفض الخادم الاتصال الآمن (شهادة غير صالحة).':
          'The server rejected the secure connection (invalid certificate).',
      'تم إلغاء الطلب.': 'The request was cancelled.',
      'استجابة غير صالحة من الخادم.': 'Invalid response from the server.',
      'انتهت الجلسة. أعد تسجيل الدخول.':
          'Session expired. Please sign in again.',
      'دورك لا يسمح بهذا الإجراء.': 'Your role does not allow this action.',
      'العملية تتعارض مع الحالة الحالية.':
          'The operation conflicts with the current state.',
      'استجابة تسجيل الدخول غير صالحة.': 'Invalid sign-in response.',
      'دور الحساب غير محدد.': 'Account role is not specified.',
      'هذا الحساب لا ينتمي إلى الفضاء المختار.':
          'This account does not belong to the selected portal.',
      'تعذر تحميل البيانات. تحقق من الشبكة والخادم.':
          'Failed to load data. Check your network and server.',
    };
    final english = knownMessages[error.message];
    if (english != null) {
      return tr(context, english, error.message);
    }
    const connectionErrorPrefix = 'تعذر الاتصال بالخادم: ';
    if (error.message.startsWith(connectionErrorPrefix)) {
      return tr(
        context,
        'Could not connect to server: {error}',
        '$connectionErrorPrefix{error}',
        <String, Object?>{
          'error': error.message.substring(connectionErrorPrefix.length),
        },
      );
    }
    final serverError = RegExp(r'^خطأ (\d+)$').firstMatch(error.message);
    if (serverError != null) {
      return tr(
        context,
        'Server error {value}',
        'خطأ {value}',
        <String, Object?>{'value': serverError.group(1)},
      );
    }
    return error.message;
  }
  return tr(
    context,
    'Failed to load data. Check your network and server.',
    'تعذر تحميل البيانات. تحقق من الشبكة والخادم.',
  );
}

/// Bouton de bascule clair / sombre dans l'AppBar.
class ThemeToggleButton extends StatelessWidget {
  const ThemeToggleButton({super.key});

  @override
  Widget build(BuildContext context) {
    final isDark = Theme.of(context).brightness == Brightness.dark;
    return IconButton(
      tooltip: isDark
          ? tr(context, 'Light mode', 'الوضع النهاري')
          : tr(context, 'Dark mode', 'الوضع الليلي'),
      onPressed: () => AppScope.read(context).toggleTheme(),
      icon: Icon(isDark ? Icons.light_mode_outlined : Icons.dark_mode_outlined),
    );
  }
}

class LanguagePicker extends StatelessWidget {
  const LanguagePicker({super.key});

  @override
  Widget build(BuildContext context) {
    final locale = AppScope.of(context).locale;
    final label = switch (locale.languageCode) {
      'fr' => 'Français',
      'ar' => 'العربية',
      _ => 'English',
    };
    return PopupMenuButton<String>(
      tooltip: tr(context, 'Change language', 'تغيير اللغة'),
      onSelected: (code) async {
        final state = AppScope.read(context);
        try {
          await state.setLocale(Locale(code));
        } catch (error) {
          if (!context.mounted) {
            rethrow;
          }
          ScaffoldMessenger.of(context).showSnackBar(
            SnackBar(
              content: Text(
                tr(
                  context,
                  'Could not save language preference: {error}',
                  'تعذر حفظ إعداد اللغة: {error}',
                  <String, Object?>{'error': error},
                ),
              ),
            ),
          );
          return;
        }
        try {
          await LocalNotifications.setLanguageCode(code);
        } catch (error) {
          if (!context.mounted) {
            rethrow;
          }
          ScaffoldMessenger.of(context).showSnackBar(
            SnackBar(
              content: Text(
                tr(
                  context,
                  'Language saved, but notification settings could not be updated: {error}',
                  'تم حفظ اللغة، لكن تعذر تحديث إعدادات الإشعارات: {error}',
                  <String, Object?>{'error': error},
                ),
              ),
            ),
          );
        }
      },
      itemBuilder: (context) => const <PopupMenuEntry<String>>[
        PopupMenuItem<String>(value: 'en', child: Text('English')),
        PopupMenuItem<String>(value: 'fr', child: Text('Français')),
        PopupMenuItem<String>(value: 'ar', child: Text('العربية')),
      ],
      child: Container(
        constraints: const BoxConstraints(minHeight: 48),
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
        decoration: BoxDecoration(
          color: surfaceCard(context),
          borderRadius: BorderRadius.circular(12),
          border:
              Border.all(color: Theme.of(context).colorScheme.outlineVariant),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: <Widget>[
            const Icon(Icons.language, size: 18),
            const SizedBox(width: 8),
            Text(tr(context, 'Language', 'اللغة')),
            const SizedBox(width: 10),
            Text(label, style: const TextStyle(fontWeight: FontWeight.w700)),
            const SizedBox(width: 4),
            const Icon(Icons.arrow_drop_down, size: 20),
          ],
        ),
      ),
    );
  }
}

/// Bandeau d'information compact émeraude clair.
class InfoBanner extends StatelessWidget {
  const InfoBanner({
    super.key,
    required this.icon,
    required this.title,
    required this.lines,
    this.trailing,
  });

  final IconData icon;
  final String title;
  final List<String> lines;
  final Widget? trailing;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        gradient: kStudentCardGradient,
        borderRadius: BorderRadius.circular(16),
      ),
      child: Row(
        children: <Widget>[
          Container(
            width: 40,
            height: 40,
            decoration: BoxDecoration(
              color: Colors.white.withValues(alpha: 0.18),
              borderRadius: BorderRadius.circular(12),
            ),
            child: Icon(icon, color: Colors.white),
          ),
          const SizedBox(width: 10),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: <Widget>[
                Text(
                  title,
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: const TextStyle(
                    color: Colors.white,
                    fontSize: 15,
                    fontWeight: FontWeight.w800,
                  ),
                ),
                const SizedBox(height: 3),
                Text(
                  lines.where((line) => line.isNotEmpty).join(' • '),
                  maxLines: 2,
                  overflow: TextOverflow.ellipsis,
                  style: TextStyle(
                    color: Colors.white.withValues(alpha: 0.85),
                    fontSize: 12,
                    height: 1.3,
                  ),
                ),
              ],
            ),
          ),
          if (trailing != null) trailing!,
        ],
      ),
    );
  }
}
