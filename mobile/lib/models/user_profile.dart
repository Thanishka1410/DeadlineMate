class UserProfile {
  final String id;
  final String name;
  final String email;
  final String timezone;
  final String createdAt;

  const UserProfile({
    required this.id,
    required this.name,
    required this.email,
    required this.timezone,
    required this.createdAt,
  });

  factory UserProfile.fromJson(Map<String, dynamic> json) {
    return UserProfile(
      id: json['id'] as String,
      name: json['name'] as String,
      email: json['email'] as String,
      timezone: json['timezone'] as String,
      createdAt: json['created_at'] as String,
    );
  }
}
