# 🎓 Voice RAG College Counsellor

A voice-calling AI **admissions counsellor** ("Ava" for the fictional *Meridian
University*) built with **LiveKit Agents (Python)** and a **Flutter** frontend.
The agent answers general admissions questions and is **grounded** by RAG over a
**static knowledge base** — it never invents dates, fees, or requirements, and
defers to the admissions office when it doesn't have an answer.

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
  - `OPENAI_API_KEY` — used for RAG embeddings (without it, RAG falls back to offline keyword search)

## Run it (three processes)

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

To talk to the agent without the frontend: `uv run python src/agent.py console`.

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
uv run pytest            # RAG retrieval + agent behavior (grounding, tool routing, currency)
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

---

<a href="https://livekit.io/">
  <img src="./.github/assets/livekit-mark.png" alt="LiveKit logo" width="100" height="100">
</a>

# LiveKit Agents Starter - Python

A complete starter project for building voice AI apps with [LiveKit Agents for Python](https://github.com/livekit/agents) and [LiveKit Cloud](https://cloud.livekit.io/).

The starter project includes:

- A simple voice AI assistant, ready for extension and customization
- A voice AI pipeline built on [LiveKit Inference](https://docs.livekit.io/agents/models/inference)
  with [models](https://docs.livekit.io/agents/models) from OpenAI, Cartesia, and Deepgram. More than 50 other model providers are supported, including [Realtime models](https://docs.livekit.io/agents/models/realtime)
- Eval suite based on the LiveKit Agents [testing & evaluation framework](https://docs.livekit.io/agents/start/testing/)
- [LiveKit Turn Detector](https://docs.livekit.io/agents/logic/turns/turn-detector/), an end-of-turn model that listens to the user's audio directly, combining semantic understanding with acoustic cues for state-of-the-art accuracy across 14 languages
- [Background voice cancellation](https://docs.livekit.io/transport/media/noise-cancellation/)
- Deep session insights from LiveKit [Agent Observability](https://docs.livekit.io/deploy/observability/)
- A Dockerfile ready for [production deployment to LiveKit Cloud](https://docs.livekit.io/deploy/agents/)

This starter app is compatible with any [custom web/mobile frontend](https://docs.livekit.io/frontends/) or [telephony](https://docs.livekit.io/telephony/).

## Using coding agents

This project is designed to work with coding agents like [Claude Code](https://claude.com/product/claude-code), [Cursor](https://www.cursor.com/), and [Codex](https://openai.com/codex/).

For your convenience, LiveKit offers both a CLI and an [MCP server](https://docs.livekit.io/reference/developer-tools/docs-mcp/) that can be used to browse and search its documentation. The [LiveKit CLI](https://docs.livekit.io/intro/basics/cli/) (`lk docs`) works with any coding agent that can run shell commands. Install it for your platform:

**macOS:**

```console
brew install livekit-cli
```

**Linux:**

```console
curl -sSL https://get.livekit.io/cli | bash
```

**Windows:**

```console
winget install LiveKit.LiveKitCLI
```

The `lk docs` subcommand requires version 2.15.0 or higher. Check your version with `lk --version` and update if needed. Once installed, your coding agent can search and browse LiveKit documentation directly from the terminal:

```console
lk docs search "voice agents"
lk docs get-page /agents/start/voice-ai-quickstart
```

See the [Using coding agents](https://docs.livekit.io/intro/coding-agents/) guide for more details, including MCP server setup.

The project includes a complete [AGENTS.md](AGENTS.md) file for these assistants. You can modify this file to suit your needs. To learn more about this file, see [https://agents.md](https://agents.md).

## Dev Setup

Create a project from this template with the LiveKit CLI (recommended):

```bash
lk cloud auth
lk agent init my-agent --template agent-starter-python
```

The CLI clones the template and configures your environment. Then follow the rest of this guide from [Run the agent](#run-the-agent).

<details>
<summary>Alternative: Manual setup without the CLI</summary>

Clone the repository and install dependencies to a virtual environment:

```console
cd agent-starter-python
uv sync
```

Sign up for [LiveKit Cloud](https://cloud.livekit.io/) then set up the environment by copying `.env.example` to `.env.local` and filling in the required keys:

- `LIVEKIT_URL`
- `LIVEKIT_API_KEY`
- `LIVEKIT_API_SECRET`

You can load the LiveKit environment automatically using the [LiveKit CLI](https://docs.livekit.io/intro/basics/cli/):

```bash
lk cloud auth
lk app env --write --destination .env.local
```

</details>

## Run the agent

Run this command to speak to your agent directly in your terminal:

```console
uv run python src/agent.py console
```

To run the agent for use with a frontend or telephony, use the `dev` command:

```console
uv run python src/agent.py dev
```

In production, use the `start` command:

```console
uv run python src/agent.py start
```

## Frontend & Telephony

Get started quickly with our pre-built frontend starter apps, or add telephony support:

| Platform | Link | Description |
|----------|----------|-------------|
| **Web** | [`livekit-examples/agent-starter-react`](https://github.com/livekit-examples/agent-starter-react) | Web voice AI assistant with React & Next.js |
| **iOS/macOS** | [`livekit-examples/agent-starter-swift`](https://github.com/livekit-examples/agent-starter-swift) | Native iOS, macOS, and visionOS voice AI assistant |
| **Flutter** | [`livekit-examples/agent-starter-flutter`](https://github.com/livekit-examples/agent-starter-flutter) | Cross-platform voice AI assistant app |
| **React Native** | [`livekit-examples/voice-assistant-react-native`](https://github.com/livekit-examples/voice-assistant-react-native) | Native mobile app with React Native & Expo |
| **Android** | [`livekit-examples/agent-starter-android`](https://github.com/livekit-examples/agent-starter-android) | Native Android app with Kotlin & Jetpack Compose |
| **Web Embed** | [`livekit-examples/agent-starter-embed`](https://github.com/livekit-examples/agent-starter-embed) | Voice AI widget for any website |
| **Telephony** | [Documentation](https://docs.livekit.io/telephony/) | Add inbound or outbound calling to your agent |

For advanced customization, see the [complete frontend guide](https://docs.livekit.io/frontends/).

## Tests and evals

This project includes a complete suite of evals, based on the LiveKit Agents [testing & evaluation framework](https://docs.livekit.io/agents/start/testing/). To run them, use `pytest`.

```console
uv run pytest
```

## Using this template repo for your own project

Once you've started your own project based on this repo, you should:

1. **Check in your `uv.lock`**: This file is currently untracked for the template, but you should commit it to your repository for reproducible builds and proper configuration management. (The same applies to `livekit.toml`, if you run your agents in LiveKit Cloud)

2. **Remove the git tracking test**: Delete the "Check files not tracked in git" step from `.github/workflows/tests.yml` since you'll now want this file to be tracked. These are just there for development purposes in the template repo itself.

3. **Add your own repository secrets**: You must [add secrets](https://docs.github.com/en/actions/how-tos/writing-workflows/choosing-what-your-workflow-does/using-secrets-in-github-actions) for `LIVEKIT_URL`, `LIVEKIT_API_KEY`, and `LIVEKIT_API_SECRET` so that the tests can run in CI.

## Deploying to production

This project is production-ready and includes a working `Dockerfile`. To deploy it to LiveKit Cloud or another environment, see the [deploying to production](https://docs.livekit.io/deploy/agents/) guide.

## Self-hosted LiveKit

You can also self-host LiveKit instead of using LiveKit Cloud. See the [self-hosting](https://docs.livekit.io/transport/self-hosting/local/) guide for more information. If you choose to self-host, you'll need to also use [model plugins](https://docs.livekit.io/agents/models/#plugins) instead of LiveKit Inference and will need to remove the [LiveKit Cloud noise cancellation](https://docs.livekit.io/transport/media/noise-cancellation/) plugin.

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
