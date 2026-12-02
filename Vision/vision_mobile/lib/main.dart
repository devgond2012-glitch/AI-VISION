import 'dart:convert';
import 'dart:math' as math;
import 'package:flutter/material.dart';
import 'package:flutter_tts/flutter_tts.dart';
import 'package:http/http.dart' as http;
import 'package:speech_to_text/speech_to_text.dart' as stt;

// Use a deployed HTTPS API for a standalone mobile app. Override for local testing:
// flutter run --dart-define=VISION_API_URL=http://YOUR_HOST_ADDRESS:8000
const apiBaseUrl = String.fromEnvironment(
  'VISION_API_URL',
  defaultValue: 'http://10.0.2.2:8000',
);

void main() => runApp(const VisionApp());

class VisionApp extends StatelessWidget {
  const VisionApp({super.key});
  @override
  Widget build(BuildContext context) => MaterialApp(
    debugShowCheckedModeBanner: false,
    theme: ThemeData.dark(useMaterial3: true).copyWith(
      colorScheme: ColorScheme.fromSeed(
        seedColor: Colors.teal,
        brightness: Brightness.dark,
      ),
    ),
    home: const ChatPage(),
  );
}

class ChatItem { ChatItem(this.id, this.title); final String id, title; }
class Message { Message(this.role, this.content); final String role, content; }

class UniverseBackground extends StatefulWidget {
  const UniverseBackground({super.key});

  @override
  State<UniverseBackground> createState() => _UniverseBackgroundState();
}

class _UniverseBackgroundState extends State<UniverseBackground>
    with SingleTickerProviderStateMixin {
  late final AnimationController _animation = AnimationController(
    vsync: this,
    duration: const Duration(seconds: 90),
  )..repeat();

  @override
  void dispose() {
    _animation.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Positioned.fill(
      child: Stack(
        children: [
          Positioned.fill(
            child: CustomPaint(painter: _UniversePainter(_animation)),
          ),
          Positioned(
            top: 60,
            right: 30,
            child: _DriftingPlanet(
              animation: _animation,
              phase: 0,
              size: 110,
              color: const Color(0xFFFFD166),
              glow: const Color(0xFFFFA726),
            ),
          ),
          Positioned(
            bottom: 180,
            left: 35,
            child: _DriftingPlanet(
              animation: _animation,
              phase: 2,
              size: 90,
              color: const Color(0xFF7DD3FC),
              glow: const Color(0xFF2563EB),
            ),
          ),
          Positioned(
            top: 180,
            left: 70,
            child: _DriftingPlanet(
              animation: _animation,
              phase: 4,
              size: 42,
              color: const Color(0xFF86EFAC),
              glow: const Color(0xFF22C55E),
            ),
          ),
          Positioned(
            bottom: 130,
            right: 60,
            child: _DriftingPlanet(
              animation: _animation,
              phase: 5,
              size: 56,
              color: const Color(0xFFFFA7C4),
              glow: const Color(0xFFEC4899),
            ),
          ),
        ],
      ),
    );
  }
}

class _UniversePainter extends CustomPainter {
  _UniversePainter(this.animation) : super(repaint: animation);

  final Animation<double> animation;

  @override
  void paint(Canvas canvas, Size size) {
    final bounds = Offset.zero & size;
    final progress = animation.value;
    canvas.drawRect(
      bounds,
      Paint()
        ..shader = const LinearGradient(
          begin: Alignment.topCenter,
          end: Alignment.bottomCenter,
          colors: [Color(0xFF030712), Color(0xFF0B1634), Color(0xFF1B1039)],
        ).createShader(bounds),
    );

    _drawNebula(canvas, size, progress, const Offset(0.18, 0.3), const Color(0xFF164E9A));
    _drawNebula(canvas, size, progress, const Offset(0.82, 0.72), const Color(0xFF6D28D9));

    final orbitPaint = Paint()
      ..color = Colors.white.withValues(alpha: 0.07)
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1;
    canvas.drawOval(
      Rect.fromCenter(
        center: Offset(size.width * 0.52, size.height * 0.46),
        width: size.width * 1.25,
        height: size.height * 0.36,
      ),
      orbitPaint,
    );
    canvas.drawOval(
      Rect.fromCenter(
        center: Offset(size.width * 0.45, size.height * 0.54),
        width: size.width * 1.55,
        height: size.height * 0.52,
      ),
      orbitPaint..color = Colors.white.withValues(alpha: 0.035),
    );

    for (var index = 0; index < 125; index++) {
      final layer = index % 3;
      final depth = layer + 1.0;
      final baseX = ((index * 73.0 + 19) % 997) / 997;
      final x = ((baseX + progress * depth * 0.035) % 1) * size.width;
      final y = ((index * 193.0 + 41) % 991) / 991 * size.height;
      final twinkle = 0.65 + 0.35 * math.sin(progress * math.pi * 2 + index * 1.7);
      final radius = layer == 2 ? 1.35 : (layer == 1 ? 0.9 : 0.55);
      final paint = Paint()
        ..color = Colors.white.withValues(alpha: twinkle * (0.32 + layer * 0.2));
      canvas.drawCircle(Offset(x, y), radius, paint);
      if (layer == 2 && index % 5 == 0) {
        canvas.drawCircle(
          Offset(x, y),
          4.5,
          Paint()..color = const Color(0xFF93C5FD).withValues(alpha: twinkle * 0.12),
        );
      }
    }
  }

  void _drawNebula(
    Canvas canvas,
    Size size,
    double progress,
    Offset anchor,
    Color color,
  ) {
    final drift = math.sin(progress * math.pi * 2) * size.width * 0.035;
    final center = Offset(anchor.dx * size.width + drift, anchor.dy * size.height);
    final radius = size.shortestSide * 0.62;
    canvas.drawCircle(
      center,
      radius,
      Paint()
        ..shader = RadialGradient(
          colors: [
            color.withValues(alpha: 0.2),
            color.withValues(alpha: 0.07),
            color.withValues(alpha: 0),
          ],
          stops: const [0, 0.45, 1],
        ).createShader(Rect.fromCircle(center: center, radius: radius)),
    );
  }

  @override
  bool shouldRepaint(covariant _UniversePainter oldDelegate) => false;
}

class _DriftingPlanet extends StatelessWidget {
  const _DriftingPlanet({
    required this.animation,
    required this.phase,
    required this.size,
    required this.color,
    required this.glow,
  });

  final Animation<double> animation;
  final double phase;
  final double size;
  final Color color;
  final Color glow;

  @override
  Widget build(BuildContext context) => AnimatedBuilder(
    animation: animation,
    child: _Planet(size: size, color: color, glow: glow),
    builder: (context, child) {
      final angle = animation.value * math.pi * 2 + phase;
      return Transform.translate(
        offset: Offset(math.cos(angle) * 8, math.sin(angle) * 10),
        child: child,
      );
    },
  );
}

class _Planet extends StatelessWidget {
  const _Planet({required this.size, required this.color, required this.glow});

  final double size;
  final Color color;
  final Color glow;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: size,
      height: size,
      decoration: BoxDecoration(
        shape: BoxShape.circle,
        gradient: RadialGradient(
          center: const Alignment(-0.35, -0.4),
          radius: 1.15,
          colors: [
            Color.lerp(color, Colors.white, 0.45)!,
            color,
            Color.lerp(color, Colors.black, 0.62)!,
          ],
          stops: const [0, 0.48, 1],
        ),
        boxShadow: [
          BoxShadow(color: glow.withValues(alpha: 0.9), blurRadius: 30, spreadRadius: 8),
        ],
      ),
    );
  }
}

class ChatPage extends StatefulWidget { const ChatPage({super.key}); @override State<ChatPage> createState() => _ChatPageState(); }
class _ChatPageState extends State<ChatPage> {
  final input = TextEditingController();
  final tts = FlutterTts();
  final speech = stt.SpeechToText();
  final messages = <Message>[];
  final chats = <ChatItem>[];
  String? activeChat;
  bool waiting = false, listening = false, voiceOn = true;

  @override void initState() { super.initState(); loadChats(); }
  @override void dispose() { input.dispose(); tts.stop(); super.dispose(); }

  Future<void> loadChats() async {
    try {
      final res = await http.get(Uri.parse('$apiBaseUrl/chats'));
      final list = jsonDecode(res.body) as List;
      setState(() {
        chats..clear()..addAll(list.map((x) => ChatItem(x['id'], x['title'])));
        if (activeChat == null && chats.isNotEmpty) openChat(chats.first.id);
      });
    } catch (_) { showError('Laptop backend se connect nahi ho raha.'); }
  }

  Future<void> newChat() async {
    try {
      final res = await http.post(Uri.parse('$apiBaseUrl/chats'), headers: {'Content-Type': 'application/json'}, body: jsonEncode({'title': 'New chat'}));
      final item = jsonDecode(res.body);
      setState(() { activeChat = item['id']; messages.clear(); });
      await loadChats();
    } catch (_) { showError('New chat create nahi hua.'); }
  }

  Future<void> openChat(String id) async {
    try {
      final res = await http.get(Uri.parse('$apiBaseUrl/chats/$id/messages'));
      final list = jsonDecode(res.body) as List;
      setState(() { activeChat = id; messages..clear()..addAll(list.map((x) => Message(x['role'], x['content']))); });
    } catch (_) { showError('Chat history load nahi hui.'); }
  }

  Future<void> deleteChat(ChatItem chat) async {
    try {
      final res = await http.delete(Uri.parse('$apiBaseUrl/chats/${chat.id}'));
      if (res.statusCode < 200 || res.statusCode >= 300) throw Exception();
      if (activeChat == chat.id) {
        activeChat = null;
        messages.clear();
      }
      await loadChats();
      if (mounted) setState(() {});
    } catch (_) { showError('Chat delete nahi hui.'); }
  }

  Future<void> send() async {
    final text = input.text.trim();
    if (text.isEmpty || waiting) return;
    if (activeChat == null) await newChat();
    input.clear();
    setState(() { messages.add(Message('user', text)); waiting = true; });
    try {
      final res = await http.post(Uri.parse('$apiBaseUrl/chats/$activeChat/messages'), headers: {'Content-Type': 'application/json'}, body: jsonEncode({'content': text}));
      final reply = jsonDecode(res.body)['content'] as String;
      setState(() => messages.add(Message('assistant', reply)));
      if (voiceOn) { await tts.setLanguage('en-IN'); await tts.speak(cleanForVoice(reply)); }
      await loadChats();
    } catch (_) { showError('Vision reply nahi kar paya.'); }
    if (mounted) setState(() => waiting = false);
  }

  String cleanForVoice(String text) => text.replaceAll(RegExp(r'Sources:[\\s\\S]*', caseSensitive: false), '').replaceAll(RegExp(r'https?://\\S+'), '').replaceAll('*', '').trim();
  void showError(String text) { if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(text))); }

  Future<void> mic() async {
    if (!listening) {
      final available = await speech.initialize(onStatus: (_) {}, onError: (_) => showError('Mic error. Permission check karo.'));
      if (!available) return;
      setState(() => listening = true);
      // ignore: deprecated_member_use
      await speech.listen(localeId: 'en_IN', onResult: (r) {
        input.text = r.recognizedWords;
        if (r.finalResult) {
          setState(() => listening = false);
          send();
        }
      });
    } else {
      await speech.stop();
      setState(() => listening = false);
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    backgroundColor: Colors.transparent,
    appBar: AppBar(
      backgroundColor: Colors.transparent,
      elevation: 0,
      title: const Text('VISION', style: TextStyle(letterSpacing: 2)),
      actions: [
        IconButton(
          icon: Icon(voiceOn ? Icons.volume_up : Icons.volume_off),
          onPressed: () {
            setState(() => voiceOn = !voiceOn);
            if (!voiceOn) tts.stop();
          },
        ),
      ],
    ),
    drawer: Drawer(
      backgroundColor: Colors.black.withValues(alpha: 0.35),
      child: SafeArea(
        child: Column(
          children: [
            ListTile(
              leading: const Icon(Icons.add, color: Colors.white),
              title: const Text('New chat', style: TextStyle(color: Colors.white)),
              onTap: () {
                Navigator.pop(context);
                newChat();
              },
            ),
            const Divider(color: Colors.white24),
            Expanded(
              child: ListView(
                children: chats
                    .map(
                      (c) => ListTile(
                        selected: c.id == activeChat,
                        selectedTileColor: Colors.white.withValues(alpha: 0.08),
                        title: Text(
                          c.title,
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: const TextStyle(color: Colors.white),
                        ),
                        onTap: () {
                          Navigator.pop(context);
                          openChat(c.id);
                        },
                        trailing: IconButton(
                          icon: const Icon(Icons.delete_outline, color: Colors.white70),
                          tooltip: 'Delete chat',
                          onPressed: () => deleteChat(c),
                        ),
                      ),
                    )
                    .toList(),
              ),
            ),
          ],
        ),
      ),
    ),
    body: Stack(
      children: [
        const UniverseBackground(),
        SafeArea(
          child: Column(
            children: [
              Expanded(
                child: ListView.builder(
                  padding: const EdgeInsets.all(12),
                  itemCount: messages.length + (waiting ? 1 : 0),
                  itemBuilder: (_, i) {
                    if (i == messages.length) {
                      return const Align(
                        alignment: Alignment.centerLeft,
                        child: Padding(
                          padding: EdgeInsets.all(8),
                          child: Text(
                            'Vision is thinking...',
                            style: TextStyle(color: Colors.white70),
                          ),
                        ),
                      );
                    }
                    final m = messages[i];
                    final isUser = m.role == 'user';
                    return Align(
                      alignment: isUser ? Alignment.centerRight : Alignment.centerLeft,
                      child: Container(
                        margin: const EdgeInsets.symmetric(vertical: 6),
                        padding: const EdgeInsets.all(12),
                        constraints: BoxConstraints(
                          maxWidth: MediaQuery.of(context).size.width * 0.78,
                        ),
                        decoration: BoxDecoration(
                          color: isUser ? Colors.indigo.withValues(alpha: 0.8) : Colors.white.withValues(alpha: 0.08),
                          border: Border.all(color: Colors.white.withValues(alpha: 0.15)),
                          borderRadius: BorderRadius.circular(18),
                        ),
                        child: Text(
                          m.content,
                          style: const TextStyle(color: Colors.white, fontSize: 15),
                        ),
                      ),
                    );
                  },
                ),
              ),
              Padding(
                padding: const EdgeInsets.all(10),
                child: Row(
                  children: [
                    IconButton(
                      icon: Icon(listening ? Icons.mic : Icons.mic_none),
                      color: listening ? Colors.pinkAccent : Colors.white,
                      onPressed: mic,
                    ),
                    Expanded(
                      child: TextField(
                        controller: input,
                        onSubmitted: (_) => send(),
                        style: const TextStyle(color: Colors.white),
                        decoration: InputDecoration(
                          filled: true,
                          fillColor: Colors.white.withValues(alpha: 0.08),
                          hintText: 'Message Vision...',
                          hintStyle: const TextStyle(color: Colors.white70),
                          border: OutlineInputBorder(
                            borderRadius: BorderRadius.circular(18),
                            borderSide: BorderSide.none,
                          ),
                        ),
                      ),
                    ),
                    IconButton(
                      icon: const Icon(Icons.send_rounded),
                      color: Colors.white,
                      onPressed: send,
                    ),
                  ],
                ),
              ),
            ],
          ),
        ),
      ],
    ),
  );
}
