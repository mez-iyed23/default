import 'package:material_ui/material_ui.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:r2_mobile/app_state.dart';
import 'package:r2_mobile/core/session_store.dart';
import 'package:r2_mobile/l10n/app_strings.dart';
import 'package:shared_preferences/shared_preferences.dart';

void main() {
  test('English is the default language and the selected locale persists',
      () async {
    SharedPreferences.setMockInitialValues(<String, Object>{});
    final store = await SessionStore.load();
    final state = AppState(store);

    expect(state.locale, const Locale('en'));
    await state.setLocale(const Locale('fr'));
    expect(state.locale, const Locale('fr'));
    expect((await SessionStore.load()).locale, const Locale('fr'));

    state.dispose();
  });

  testWidgets('French and Arabic copy follows locale and Arabic is RTL',
      (tester) async {
    await tester.pumpWidget(
      MaterialApp(
        locale: const Locale('fr'),
        supportedLocales: const <Locale>[
          Locale('en'),
          Locale('fr'),
          Locale('ar'),
        ],
        localizationsDelegates: GlobalMaterialLocalizations.delegates,
        home: Builder(
          builder: (context) => Text(tr(context, 'Home', 'الرئيسية')),
        ),
      ),
    );
    expect(find.text('Accueil'), findsOneWidget);

    var direction = TextDirection.ltr;
    await tester.pumpWidget(
      MaterialApp(
        locale: const Locale('ar'),
        supportedLocales: const <Locale>[
          Locale('en'),
          Locale('fr'),
          Locale('ar'),
        ],
        localizationsDelegates: GlobalMaterialLocalizations.delegates,
        home: Builder(
          builder: (context) {
            direction = Directionality.of(context);
            return Text(tr(context, 'Home', 'الرئيسية'));
          },
        ),
      ),
    );

    expect(find.text('الرئيسية'), findsOneWidget);
    expect(direction, TextDirection.rtl);
  });
}
