import 'package:material_ui/material_ui.dart';

import 'app_state.dart';
import 'core/app_scope.dart';
import 'core/session_store.dart';
import 'screens/login_screen.dart';
import 'screens/professor/professor_shell.dart';
import 'screens/student/student_shell.dart';
import 'services/local_notifications.dart';
import 'theme.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  final store = await SessionStore.load();
  try {
    await LocalNotifications.init(store.locale.languageCode);
  } catch (_) {
    // Notifications système indisponibles (autorisation refusée, etc.).
  }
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

  Widget _home(AppState state) {
    if (!state.isSignedIn) {
      return LoginScreen(initialBaseUrl: state.store.baseUrl);
    }
    if (state.isProfessor) {
      return const ProfessorShell();
    }
    return const StudentShell();
  }

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: widget.state,
      builder: (context, _) {
        return MaterialApp(
          title: 'R2 Pédagogie',
          debugShowCheckedModeBanner: false,
          theme: buildAppTheme(Brightness.light),
          darkTheme: buildAppTheme(Brightness.dark),
          themeMode: widget.state.themeMode,
          locale: widget.state.locale,
          supportedLocales: const <Locale>[
            Locale('en'),
            Locale('fr'),
            Locale('ar'),
          ],
          localizationsDelegates: GlobalMaterialLocalizations.delegates,
          builder: (context, child) => AppScope(
            state: widget.state,
            child: child ?? const SizedBox.shrink(),
          ),
          home: _home(widget.state),
        );
      },
    );
  }
}
