import 'package:flutter/material.dart';

/// One line of conversation transcript.
class TranscriptLine {
  TranscriptLine({
    required this.id,
    required this.text,
    required this.isAgent,
    required this.isFinal,
  });

  final String id;
  String text;
  final bool isAgent;
  bool isFinal;
}

/// A scrolling list of the conversation transcript (student + counsellor).
class TranscriptView extends StatelessWidget {
  const TranscriptView({
    super.key,
    required this.lines,
    required this.counsellorName,
    required this.scrollController,
  });

  final List<TranscriptLine> lines;
  final String counsellorName;
  final ScrollController scrollController;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    if (lines.isEmpty) {
      return Center(
        child: Text(
          'Your conversation will appear here.',
          style: theme.textTheme.bodyMedium?.copyWith(
            color: theme.colorScheme.onSurfaceVariant,
          ),
        ),
      );
    }

    return ListView.builder(
      controller: scrollController,
      padding: const EdgeInsets.all(12),
      itemCount: lines.length,
      itemBuilder: (context, index) {
        final line = lines[index];
        final speaker = line.isAgent ? counsellorName : 'You';
        final align =
            line.isAgent ? CrossAxisAlignment.start : CrossAxisAlignment.end;
        final bubbleColor = line.isAgent
            ? theme.colorScheme.secondaryContainer
            : theme.colorScheme.primaryContainer;
        final textColor = line.isAgent
            ? theme.colorScheme.onSecondaryContainer
            : theme.colorScheme.onPrimaryContainer;

        return Padding(
          padding: const EdgeInsets.symmetric(vertical: 4),
          child: Column(
            crossAxisAlignment: align,
            children: [
              Text(
                speaker,
                style: theme.textTheme.labelSmall?.copyWith(
                  color: theme.colorScheme.onSurfaceVariant,
                ),
              ),
              const SizedBox(height: 2),
              Container(
                constraints: const BoxConstraints(maxWidth: 320),
                padding:
                    const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
                decoration: BoxDecoration(
                  color: bubbleColor,
                  borderRadius: BorderRadius.circular(16),
                ),
                child: Text(
                  line.text,
                  style: theme.textTheme.bodyMedium?.copyWith(color: textColor),
                ),
              ),
            ],
          ),
        );
      },
    );
  }
}
