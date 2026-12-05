import 'package:material_ui/material_ui.dart';

/// Palette : fond menthe gris clair, cartes émeraude, barre charbon.
const Color kEmerald = Color(0xFF0E8A6A);
const Color kEmeraldDark = Color(0xFF0A6E54);
const Color kCharcoal = Color(0xFF2B303C);
const Color kMint = Color(0xFFF2F6F4);
const Color kDarkBackground = Color(0xFF12161A);
const Color kLightCard = Color(0xFFFFFFFF);
const Color kDarkCard = Color(0xFF1B2027);
const Color kDanger = Color(0xFFD64545);
const Color kAmber = Color(0xFFE09B2D);

/// Thème Material 3 décliné en clair et en sombre.
ThemeData buildAppTheme(Brightness brightness) {
  final isDark = brightness == Brightness.dark;
  final scheme = ColorScheme.fromSeed(
    seedColor: kEmerald,
    brightness: brightness,
  ).copyWith(
    primary: kEmerald,
    onPrimary: Colors.white,
    secondary: kEmerald,
    onSecondary: Colors.white,
    surface: isDark ? kDarkBackground : kMint,
    onSurface: isDark ? const Color(0xFFE8EDF1) : const Color(0xFF14201C),
    surfaceContainerHighest:
        isDark ? kDarkCard : const Color(0xFFE3ECE8),
    error: kDanger,
    outlineVariant: isDark ? const Color(0xFF2C343D) : const Color(0xFFD3E0DA),
  );

  final base = ThemeData(
    useMaterial3: true,
    brightness: brightness,
    colorScheme: scheme,
    scaffoldBackgroundColor: scheme.surface,
  );

  return base.copyWith(
    appBarTheme: AppBarTheme(
      backgroundColor: scheme.surface,
      foregroundColor: scheme.onSurface,
      elevation: 0,
      scrolledUnderElevation: 0,
      centerTitle: false,
      titleTextStyle: TextStyle(
        fontSize: 20,
        fontWeight: FontWeight.w800,
        color: scheme.onSurface,
        letterSpacing: -0.2,
      ),
    ),
    snackBarTheme: const SnackBarThemeData(behavior: SnackBarBehavior.floating),
    dividerColor: scheme.outlineVariant,
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: isDark ? kDarkCard : Colors.white,
      contentPadding:
          const EdgeInsets.symmetric(horizontal: 12, vertical: 12),
      border: OutlineInputBorder(
        borderRadius: BorderRadius.circular(12),
        borderSide: BorderSide(color: scheme.outlineVariant),
      ),
      enabledBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(12),
        borderSide: BorderSide(color: scheme.outlineVariant),
      ),
      focusedBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(12),
        borderSide: const BorderSide(color: kEmerald, width: 1.6),
      ),
    ),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        backgroundColor: kEmerald,
        foregroundColor: Colors.white,
        minimumSize: const Size.fromHeight(48),
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(12),
        ),
        textStyle: const TextStyle(fontWeight: FontWeight.w700),
      ),
    ),
    textButtonTheme: TextButtonThemeData(
      style: TextButton.styleFrom(
        foregroundColor: kEmerald,
        minimumSize: const Size(48, 48),
      ),
    ),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(
        foregroundColor: kEmerald,
        side: const BorderSide(color: kEmerald),
        minimumSize: const Size(64, 48),
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(12),
        ),
      ),
    ),
    progressIndicatorTheme: const ProgressIndicatorThemeData(color: kEmerald),
    floatingActionButtonTheme:
        const FloatingActionButtonThemeData(backgroundColor: kEmerald),
  );
}

/// Couleur de carte standard selon le thème courant.
Color surfaceCard(BuildContext context) =>
    Theme.of(context).brightness == Brightness.dark ? kDarkCard : kLightCard;

/// Dégradé émeraude des cartes principales.
const LinearGradient kStudentCardGradient = LinearGradient(
  colors: <Color>[kEmerald, kEmeraldDark],
  begin: Alignment.topLeft,
  end: Alignment.bottomRight,
);
