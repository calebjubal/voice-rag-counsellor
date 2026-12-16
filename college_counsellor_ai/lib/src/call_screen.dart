import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:livekit_client/livekit_client.dart';
import 'package:permission_handler/permission_handler.dart';

import 'config.dart';
import 'token_service.dart';
import 'widgets/agent_visualizer.dart';
import 'widgets/transcript_view.dart';

/// Participant attribute key the agent publishes its state under
/// (one of: initializing, listening, thinking, speaking, idle).
const String kAgentStateAttribute = 'lk.agent.state';

enum CallState { idle, connecting, connected, error }

class CallScreen extends StatefulWidget {
  const CallScreen({super.key});

  @override
  State<CallScreen> createState() => _CallScreenState();
}

class _CallScreenState extends State<CallScreen> {
  CallState _state = CallState.idle;
  String? _error;

  Room? _room;
  EventsListener<RoomEvent>? _listener;
  RemoteParticipant? _agent;
  String _agentState = '';
  bool _micEnabled = true;

  final List<TranscriptLine> _transcript = [];
  final Map<String, int> _transcriptIndex = {};
  final ScrollController _scrollController = ScrollController();

  @override
  void dispose() {
    _teardown();
    _scrollController.dispose();
    super.dispose();
  }

  Future<void> _connect() async {
    setState(() {
      _state = CallState.connecting;
      _error = null;
      _transcript.clear();
      _transcriptIndex.clear();
    });

    try {
      await _ensureMicPermission();

      final details = await TokenService(
        AppConfig.tokenServerUrl,
      ).fetchConnectionDetails();

      final room = Room();
      final listener = room.createListener();
      // Keep these before connecting, so a failure part-way still ends the call.
      _room = room;
      _listener = listener;
      _bindEvents(room, listener);

      await room.connect(details.serverUrl, details.token);
      await room.localParticipant?.setMicrophoneEnabled(true);

      if (!mounted) {
        await _teardown();
        return;
      }
      setState(() {
        _micEnabled = true;
        _state = CallState.connected;
      });
      _refreshAgent();
    } catch (e) {
      await _teardown();
      if (!mounted) return;
      setState(() {
        _state = CallState.error;
        _error = e.toString();
      });
    }
  }

  Future<void> _ensureMicPermission() async {
    final isMobile = !kIsWeb &&
        (defaultTargetPlatform == TargetPlatform.android ||
            defaultTargetPlatform == TargetPlatform.iOS);
    if (!isMobile) return; // Desktop/web prompt via the OS/browser directly.
    final status = await Permission.microphone.request();
    if (!status.isGranted) {
      throw Exception('Microphone permission is required to start the call.');
    }
  }

  void _bindEvents(Room room, EventsListener<RoomEvent> listener) {
    listener
      ..on<RoomDisconnectedEvent>((_) {
        if (mounted) _teardown();
      })
      ..on<ParticipantConnectedEvent>((_) => _refreshAgent())
      ..on<ParticipantDisconnectedEvent>((_) => _refreshAgent())
      ..on<ParticipantAttributesChanged>((_) => _refreshAgent())
      ..on<ActiveSpeakersChangedEvent>((_) {
        if (mounted) setState(() {}); // refresh visualizer
      })
      ..on<TranscriptionEvent>(_onTranscription);
  }

  void _refreshAgent() {
    final room = _room;
    if (room == null) return;
    RemoteParticipant? agent;
    for (final p in room.remoteParticipants.values) {
      if (p.kind == ParticipantKind.AGENT) {
        agent = p;
        break;
      }
    }
    if (!mounted) return;
    setState(() {
      _agent = agent;
      _agentState = agent?.attributes[kAgentStateAttribute] ?? '';
    });
  }

  void _onTranscription(TranscriptionEvent event) {
    final localIdentity = _room?.localParticipant?.identity;
    final isAgent = event.participant.identity != localIdentity;
    for (final segment in event.segments) {
      final existing = _transcriptIndex[segment.id];
      if (existing != null) {
        _transcript[existing]
          ..text = segment.text
          ..isFinal = segment.isFinal;
      } else {
        _transcriptIndex[segment.id] = _transcript.length;
        _transcript.add(
          TranscriptLine(
            id: segment.id,
            text: segment.text,
            isAgent: isAgent,
            isFinal: segment.isFinal,
          ),
        );
      }
    }
    if (mounted) setState(() {});
    _scrollToBottom();
  }

  void _scrollToBottom() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (_scrollController.hasClients) {
        _scrollController.animateTo(
          _scrollController.position.maxScrollExtent,
          duration: const Duration(milliseconds: 200),
          curve: Curves.easeOut,
        );
      }
    });
  }

  Future<void> _toggleMic() async {
    final lp = _room?.localParticipant;
    if (lp == null) return;
    final next = !_micEnabled;
    await lp.setMicrophoneEnabled(next);
    if (mounted) setState(() => _micEnabled = next);
  }

  Future<void> _teardown() async {
    await _listener?.dispose();
    await _room?.dispose();
    _listener = null;
    _room = null;
    _agent = null;
    _agentState = '';
    if (mounted) {
      setState(() => _state = CallState.idle);
    }
  }

  // ---- UI ----

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: Text('${AppConfig.counsellorName} · Admissions Counsellor'),
        centerTitle: true,
      ),
      body: switch (_state) {
        CallState.idle => _IdleView(onStart: _connect),
        CallState.connecting => const _ConnectingView(),
        CallState.error => _ErrorView(message: _error ?? 'Something went wrong.', onRetry: _connect),
        CallState.connected => _buildConnected(context),
      },
    );
  }

  Widget _buildConnected(BuildContext context) {
    final theme = Theme.of(context);
    final speaking = _agentState == 'speaking' || (_agent?.isSpeaking ?? false);
    return Column(
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 24, 16, 8),
          child: Column(
            children: [
              AgentVisualizer(
                level: _agent?.audioLevel ?? 0,
                speaking: speaking,
              ),
              const SizedBox(height: 12),
              Text(
                _agentStateLabel(),
                style: theme.textTheme.titleMedium?.copyWith(
                  color: theme.colorScheme.primary,
                ),
              ),
            ],
          ),
        ),
        const Divider(height: 1),
        Expanded(
          child: TranscriptView(
            lines: _transcript,
            counsellorName: AppConfig.counsellorName,
            scrollController: _scrollController,
          ),
        ),
        SafeArea(
          top: false,
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Row(
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                FloatingActionButton(
                  heroTag: 'mic',
                  onPressed: _toggleMic,
                  backgroundColor: _micEnabled
                      ? theme.colorScheme.secondaryContainer
                      : theme.colorScheme.errorContainer,
                  foregroundColor: _micEnabled
                      ? theme.colorScheme.onSecondaryContainer
                      : theme.colorScheme.onErrorContainer,
                  child: Icon(_micEnabled ? Icons.mic : Icons.mic_off),
                ),
                const SizedBox(width: 24),
                FloatingActionButton.extended(
                  heroTag: 'end',
                  onPressed: _teardown,
                  backgroundColor: theme.colorScheme.error,
                  foregroundColor: theme.colorScheme.onError,
                  icon: const Icon(Icons.call_end),
                  label: const Text('End call'),
                ),
              ],
            ),
          ),
        ),
      ],
    );
  }

  String _agentStateLabel() {
    switch (_agentState) {
      case 'listening':
        return 'Listening…';
      case 'thinking':
        return 'Thinking…';
      case 'speaking':
        return 'Speaking…';
      case 'initializing':
        return 'Getting ready…';
      default:
        return 'Connected';
    }
  }
}

class _IdleView extends StatelessWidget {
  const _IdleView({required this.onStart});
  final VoidCallback onStart;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(32),
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Icon(Icons.school_outlined, size: 72, color: theme.colorScheme.primary),
            const SizedBox(height: 16),
            Text(
              '${AppConfig.universityName} Admissions',
              style: theme.textTheme.headlineSmall,
              textAlign: TextAlign.center,
            ),
            const SizedBox(height: 8),
            Text(
              'Talk to ${AppConfig.counsellorName}, your admissions counsellor, about '
              'deadlines, requirements, tuition, scholarships, and more.',
              style: theme.textTheme.bodyMedium?.copyWith(
                color: theme.colorScheme.onSurfaceVariant,
              ),
              textAlign: TextAlign.center,
            ),
            const SizedBox(height: 32),
            FilledButton.icon(
              onPressed: onStart,
              icon: const Icon(Icons.call),
              label: const Padding(
                padding: EdgeInsets.symmetric(vertical: 8, horizontal: 8),
                child: Text('Start call'),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _ConnectingView extends StatelessWidget {
  const _ConnectingView();

  @override
  Widget build(BuildContext context) {
    return const Center(
      child: Column(
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          CircularProgressIndicator(),
          SizedBox(height: 16),
          Text('Connecting you to the counsellor…'),
        ],
      ),
    );
  }
}

class _ErrorView extends StatelessWidget {
  const _ErrorView({required this.message, required this.onRetry});
  final String message;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(32),
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Icon(Icons.error_outline, size: 56, color: theme.colorScheme.error),
            const SizedBox(height: 16),
            Text('Could not connect', style: theme.textTheme.titleLarge),
            const SizedBox(height: 8),
            Text(
              message,
              style: theme.textTheme.bodySmall?.copyWith(
                color: theme.colorScheme.onSurfaceVariant,
              ),
              textAlign: TextAlign.center,
            ),
            const SizedBox(height: 24),
            FilledButton.icon(
              onPressed: onRetry,
              icon: const Icon(Icons.refresh),
              label: const Text('Try again'),
            ),
          ],
        ),
      ),
    );
  }
}
