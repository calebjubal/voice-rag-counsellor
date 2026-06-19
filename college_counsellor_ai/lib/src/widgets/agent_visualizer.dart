import 'dart:math' as math;

import 'package:flutter/material.dart';

/// A simple animated bar visualizer that reacts to the agent's speech.
///
/// [level] is the agent's current audio level (0..1); [speaking] drives the
/// overall amplitude so the bars come alive while the counsellor is talking
/// and settle into a gentle idle pulse otherwise.
class AgentVisualizer extends StatefulWidget {
  const AgentVisualizer({
    super.key,
    required this.level,
    required this.speaking,
    this.barCount = 5,
    this.color,
  });

  final double level;
  final bool speaking;
  final int barCount;
  final Color? color;

  @override
  State<AgentVisualizer> createState() => _AgentVisualizerState();
}

class _AgentVisualizerState extends State<AgentVisualizer>
    with SingleTickerProviderStateMixin {
  late final AnimationController _controller;

  @override
  void initState() {
    super.initState();
    _controller = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 900),
    )..repeat();
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final color = widget.color ?? Theme.of(context).colorScheme.primary;
    return SizedBox(
      height: 64,
      child: AnimatedBuilder(
        animation: _controller,
        builder: (context, _) {
          return Row(
            mainAxisAlignment: MainAxisAlignment.center,
            crossAxisAlignment: CrossAxisAlignment.center,
            children: List.generate(widget.barCount, (i) {
              final phase = _controller.value * 2 * math.pi + i * 0.9;
              // Idle pulse amplitude vs. active speaking amplitude.
              final base = widget.speaking ? 0.45 : 0.12;
              final reactive = widget.speaking
                  ? (0.45 * widget.level.clamp(0.0, 1.0))
                  : 0.0;
              final wave = (math.sin(phase) + 1) / 2; // 0..1
              final fraction = (base + reactive + 0.15 * wave).clamp(0.05, 1.0);
              return Padding(
                padding: const EdgeInsets.symmetric(horizontal: 4),
                child: AnimatedContainer(
                  duration: const Duration(milliseconds: 120),
                  width: 10,
                  height: 8 + fraction * 56,
                  decoration: BoxDecoration(
                    color: color,
                    borderRadius: BorderRadius.circular(6),
                  ),
                ),
              );
            }),
          );
        },
      ),
    );
  }
}
