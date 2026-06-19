import 'package:flutter/material.dart';

import 'src/call_screen.dart';

void main() {
  runApp(const CounsellorApp());
}

class CounsellorApp extends StatelessWidget {
  const CounsellorApp({super.key});

  @override
  Widget build(BuildContext context) {
    final colorScheme = ColorScheme.fromSeed(
      seedColor: const Color(0xFF1F4E79), // Meridian indigo
      brightness: Brightness.light,
    );
    return MaterialApp(
      title: 'Meridian Admissions Counsellor',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        colorScheme: colorScheme,
        useMaterial3: true,
      ),
      home: const CallScreen(),
    );
  }
}
