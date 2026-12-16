# Voice RAG College Counsellor

A voice-calling AI **admissions counsellor** ("Ava" for the fictional *Meridian
University*) built with **LiveKit Agents (Python)** and a **Flutter** frontend.
The agent answers general admissions questions and is **grounded** by RAG over a
**static knowledge base** — it is told to look facts up rather than guess, and to
point callers to the admissions office when it doesn't have an answer.

> Tech stack: Python (LiveKit Agents) · Flutter (LiveKit client) · static-file RAG
> (OpenAI embeddings + in-memory cosine search, with an offline keyword fallback).

## Architecture

```
Flutter app  ──POST /getToken──►  Token server (FastAPI, src/token_server.py)
   │                                  └─ mints a JWT with agent dispatch for "my-agent"
   └── WebRTC (LIVEKIT_URL, token) ─► LiveKit Cloud room ─► dispatches the agent
                                                              │
   Agent (src/agent.py) ── search_knowledge_base tool ──► RAG (src/rag.py)
                        ── convert_currency tool             └─ src/knowledge_base/*.md (static files)
                                                             └─ OpenAI embeddings + NumPy cosine
```

See [docs/counsellor_design.md](docs/counsellor_design.md) for the full
per-query handling playbook and design rationale.

## Prerequisites

- Python with [`uv`](https://docs.astral.sh/uv/), and (for the frontend) the Flutter SDK.
- A LiveKit Cloud project and an OpenAI API key. Copy `.env.example` to `.env.local` and fill in:
  - `LIVEKIT_URL`, `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET`
  - `OPENAI_API_KEY` — optional, used for RAG embeddings (without it, or if OpenAI stops responding mid-call, search uses offline keywords)

## Quickest demo (no phone app)

```bash
uv sync
uv run python src/agent.py console          # talk to Ava through your microphone
uv run python src/agent.py console --text   # or type to her
```

This needs only the three `LIVEKIT_*` values. LiveKit runs the speech and language models.

## Run it with the app (three processes)

```bash
# 0) Install Python deps
uv sync

# 1) Token server (terminal 1) — mints tokens for the Flutter app on :8080
uv run python src/token_server.py

# 2) Agent worker (terminal 2)
uv run python src/agent.py dev

# 3) Flutter app (terminal 3)
cd college_counsellor_ai
flutter pub get
flutter run            # pick a device: chrome, windows, an Android emulator, etc.
```

Then tap **Start call** and talk to Ava. Try: *"When is the regular decision
deadline?"*, *"How much is tuition in euros?"*, *"What scholarships are there?"*,
or something off-topic to see her decline rather than guess.

### Talking to the token server from a device

`AppConfig` in [lib/src/config.dart](college_counsellor_ai/lib/src/config.dart)
defaults to `http://localhost:8080`, except the Android emulator which uses
`http://10.0.2.2:8080`. For a physical device, point it at your machine's LAN IP:

```bash
flutter run --dart-define=TOKEN_SERVER_URL=http://192.168.1.50:8080
```

## LiveKit Flutter SDK (forked from source)

The app depends on a **fork** of the LiveKit Flutter SDK —
[calebjubal/client-sdk-flutter](https://github.com/calebjubal/client-sdk-flutter)
(tracks upstream `main`, currently slightly ahead of the published `2.8.0`) —
instead of the pub.dev `livekit_client`. It is wired as a **git dependency** in
[college_counsellor_ai/pubspec.yaml](college_counsellor_ai/pubspec.yaml):

```yaml
livekit_client:
  git:
    url: https://github.com/calebjubal/client-sdk-flutter.git
    ref: main
```

`flutter pub get` clones the fork and records the exact commit in `pubspec.lock`,
so builds stay reproducible. A Flutter SDK package has **no separate build step**:
its Dart is compiled with the app, and its native code is built by each platform's
plugin during the host app's build. To run the SDK on its own, use its bundled
`example/` app.

**To modify the SDK locally**, clone the fork beside this repo and switch to a
path dependency so edits take effect immediately:

```bash
git clone https://github.com/calebjubal/client-sdk-flutter.git
# then in college_counsellor_ai/pubspec.yaml replace the git dependency with:
#   livekit_client:
#     path: ../client-sdk-flutter
cd college_counsellor_ai && flutter pub get
```

The SDK is a single package (not a melos monorepo) and ships generated
`*.g.dart` files, so consuming it needs no codegen. Only if you edit its
`@JsonSerializable` models do you regenerate them inside the SDK:

```bash
cd client-sdk-flutter && dart pub get && dart run build_runner build
```

Switching to the fork is independent of the Windows build note below — that hook
comes from `path_provider_foundation`, not from the LiveKit SDK.

## Tests

```bash
uv run pytest                     # tests that need LiveKit credentials are skipped without them
uv run ruff check src tests
cd college_counsellor_ai && flutter analyze && flutter test
```

## Note: Windows builds with a space in your path (handled)

`path_provider_foundation` 2.6.0+ ships an `objective_c` **native-assets build
hook** that Flutter invokes without quoting the path, so on a Windows username
containing a space (e.g. `C:\Users\Caleb Chandrasekar\...`) `flutter run/build`
would fail with `'C:\Users\Caleb' is not recognized as an internal or external
command`.

This is **handled** by a `dependency_overrides` entry in
[college_counsellor_ai/pubspec.yaml](college_counsellor_ai/pubspec.yaml) pinning
`path_provider_foundation` to `2.5.1` — the last method-channel version, before
the FFI/`objective_c` migration. With that pin in place the app builds and runs
on Windows out of the box (verified with `flutter build web`), including
`flutter run -d chrome`. The pin only affects the darwin path_provider
implementation, which this app does not use directly; you can drop it once the
upstream Flutter toolchain quotes native-asset hook paths. macOS and Linux are
unaffected either way.

## Limits

- Currency conversion uses fixed approximate rates, and Ava says so. Connect a live rate service before real use.
- Meridian University and everything in its knowledge base are fictional.
- The token server has no sign-in. Add one before putting it online.

## Credits

Built on LiveKit's MIT-licensed [Python agent starter](https://github.com/livekit-examples/agent-starter-python).
The counsellor, knowledge base, retrieval, tools, token server and Flutter app were added here. See [LICENSE](LICENSE).
