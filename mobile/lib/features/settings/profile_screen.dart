import 'package:deadlinemate_ai/features/settings/settings_provider.dart';
import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

class ProfileScreen extends StatefulWidget {
  const ProfileScreen({super.key});

  @override
  State<ProfileScreen> createState() => _ProfileScreenState();
}

class _ProfileScreenState extends State<ProfileScreen> {
  final _nameController = TextEditingController();
  final _emailController = TextEditingController();
  final _timezoneController = TextEditingController(text: 'Asia/Kolkata');
  final _apiUrlController = TextEditingController();

  @override
  void initState() {
    super.initState();
    final settings = context.read<SettingsProvider>();
    _apiUrlController.text = settings.apiBaseUrl;
    _nameController.text = settings.profile?.name ?? 'Student';
    _emailController.text =
        settings.profile?.email ?? 'student@deadlinemate.local';
    _timezoneController.text = settings.profile?.timezone ?? 'Asia/Kolkata';

    settings.loadProfile().then((_) {
      if (!mounted) return;
      final p = settings.profile;
      if (p != null) {
        _nameController.text = p.name;
        _emailController.text = p.email;
        _timezoneController.text = p.timezone;
      }
    });
  }

  @override
  void dispose() {
    _nameController.dispose();
    _emailController.dispose();
    _timezoneController.dispose();
    _apiUrlController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final settings = context.watch<SettingsProvider>();

    return Scaffold(
      appBar: AppBar(title: const Text('Profile & Preferences')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          TextField(
            controller: _nameController,
            decoration: const InputDecoration(labelText: 'Student Name'),
          ),
          const SizedBox(height: 12),
          TextField(
            controller: _emailController,
            decoration: const InputDecoration(labelText: 'Email'),
          ),
          const SizedBox(height: 12),
          TextField(
            controller: _timezoneController,
            decoration: const InputDecoration(
              labelText: 'IANA Timezone (e.g. Asia/Kolkata)',
            ),
          ),
          const SizedBox(height: 12),
          TextField(
            controller: _apiUrlController,
            decoration: const InputDecoration(
              labelText: 'FastAPI Backend Base URL',
            ),
          ),
          const SizedBox(height: 16),
          Card(
            child: Padding(
              padding: const EdgeInsets.all(14),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text(
                    'Appearance',
                    style: TextStyle(fontWeight: FontWeight.w600),
                  ),
                  const SizedBox(height: 10),
                  SegmentedButton<ThemeMode>(
                    segments: const [
                      ButtonSegment(value: ThemeMode.system, label: Text('System')),
                      ButtonSegment(value: ThemeMode.light, label: Text('Light')),
                      ButtonSegment(value: ThemeMode.dark, label: Text('Dark')),
                    ],
                    selected: {settings.themeMode},
                    onSelectionChanged: (sel) =>
                        settings.setThemeMode(sel.first),
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 20),
          FilledButton(
            onPressed: () async {
              await settings.setApiBaseUrl(_apiUrlController.text);
              final ok = await settings.saveProfile(
                name: _nameController.text.trim(),
                email: _emailController.text.trim(),
                timezone: _timezoneController.text.trim(),
              );
              if (!context.mounted) return;
              ScaffoldMessenger.of(context).showSnackBar(
                SnackBar(
                  content: Text(
                    ok
                        ? 'Profile and preferences saved to backend.'
                        : 'Saved local API URL (backend offline for profile sync).',
                  ),
                ),
              );
            },
            child: const Text('Save Preferences'),
          ),
        ],
      ),
    );
  }
}
