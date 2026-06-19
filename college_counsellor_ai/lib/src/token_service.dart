import 'dart:convert';

import 'package:http/http.dart' as http;

/// Connection details returned by the token server.
class ConnectionDetails {
  const ConnectionDetails({
    required this.serverUrl,
    required this.token,
    required this.roomName,
  });

  final String serverUrl;
  final String token;
  final String roomName;
}

/// Fetches LiveKit connection tokens from the development token server.
///
/// The server (src/token_server.py) implements LiveKit's standard token
/// endpoint and injects agent dispatch so the counsellor agent joins the room.
class TokenService {
  TokenService(this.baseUrl);

  final String baseUrl;

  Future<ConnectionDetails> fetchConnectionDetails({
    String participantName = 'Prospective Student',
  }) async {
    final uri = Uri.parse('$baseUrl/getToken');
    final http.Response response;
    try {
      response = await http
          .post(
            uri,
            headers: const {'Content-Type': 'application/json'},
            body: jsonEncode({'participant_name': participantName}),
          )
          .timeout(const Duration(seconds: 10));
    } catch (e) {
      throw TokenServiceException(
        'Could not reach the token server at $baseUrl.\n'
        'Is it running? Start it with: uv run python src/token_server.py\n'
        'Details: $e',
      );
    }

    if (response.statusCode != 200 && response.statusCode != 201) {
      throw TokenServiceException(
        'Token server returned ${response.statusCode}: ${response.body}',
      );
    }

    final data = jsonDecode(response.body) as Map<String, dynamic>;
    return ConnectionDetails(
      serverUrl: data['server_url'] as String,
      token: data['participant_token'] as String,
      roomName: (data['room_name'] ?? '') as String,
    );
  }
}

class TokenServiceException implements Exception {
  TokenServiceException(this.message);
  final String message;
  @override
  String toString() => message;
}
