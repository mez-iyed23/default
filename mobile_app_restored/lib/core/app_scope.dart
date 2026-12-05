import 'package:flutter/widgets.dart';

import '../app_state.dart';

/// Accès à l'état applicatif depuis n'importe quel écran.
class AppScope extends InheritedNotifier<AppState> {
  const AppScope({
    super.key,
    required AppState state,
    required super.child,
  }) : super(notifier: state);

  static AppState of(BuildContext context) {
    final scope = context.dependOnInheritedWidgetOfExactType<AppScope>();
    assert(scope != null, 'AppScope est absent de l\'arbre de widgets.');
    return scope!.notifier!;
  }

  static AppState read(BuildContext context) {
    final scope = context.getInheritedWidgetOfExactType<AppScope>();
    assert(scope != null, 'AppScope est absent de l\'arbre de widgets.');
    return scope!.notifier!;
  }
}
