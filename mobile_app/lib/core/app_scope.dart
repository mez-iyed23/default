import 'package:flutter/widgets.dart';

import '../app_state.dart';

/// Expose l'état applicatif à tout l'arbre de widgets.
class AppScope extends InheritedNotifier<AppState> {
  const AppScope({
    super.key,
    required AppState state,
    required Widget child,
  }) : super(notifier: state, child: child);

  /// Accès avec abonnement : le widget se reconstruit quand l'état change.
  static AppState of(BuildContext context) {
    final scope = context.dependOnInheritedWidgetOfExactType<AppScope>();
    assert(scope != null, 'AppScope absent de l\'arbre de widgets.');
    return scope!.notifier!;
  }

  /// Accès ponctuel (callbacks, `initState`) sans abonnement.
  static AppState read(BuildContext context) {
    final scope = context.getInheritedWidgetOfExactType<AppScope>();
    assert(scope != null, 'AppScope absent de l\'arbre de widgets.');
    return scope!.notifier!;
  }
}
