import 'package:flutter/material.dart';

import 'app_state.dart';
import 'core/app_scope.dart';
import 'core/session_store.dart';
import 'screens/home_shell.dart';
import 'screens/login_screen.dart';
import 'theme.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  final store = await SessionStore.load();
  runApp(R2MobileApp(state: AppState(store)));
}

class R2MobileApp extends StatefulWidget {
  const R2MobileApp({super.key, required this.state});

  final AppState state;

  @override
  State<R2MobileApp> createState() => _R2MobileAppState();
}

class _R2MobileAppState extends State<R2MobileApp> {
  @override
  void dispose() {
    widget.state.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: widget.state,
      builder: (context, _) {
        return MaterialApp(
          title: 'R2 Pédagogie',
          debugShowCheckedModeBanner: false,
          theme: buildAppTheme(),
          builder: (context, child) => AppScope(
            state: widget.state,
            child: child ?? const SizedBox.shrink(),
          ),
          home: widget.state.isSignedIn
              ? const HomeShell()
              : LoginScreen(initialBaseUrl: widget.state.store.baseUrl),
        );
      },
    );
  }
}
