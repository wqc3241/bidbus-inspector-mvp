// Tesla only: the seller's Vehicle Condition Report. The inspector shows a QR code (or shares the link); the seller
// signs in to Tesla on their own phone and Bidbus reads the car once. The reading goes on both reports (server app/tesla.py).
import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:lucide_icons_flutter/lucide_icons.dart';
import 'package:qr_flutter/qr_flutter.dart';
import 'package:share_plus/share_plus.dart';

import '../data/ql.dart';
import '../logic/insp.dart';
import '../screens/home.dart' show carLine;
import '../services/api.dart';
import '../services/store.dart';
import 'ui.dart';

bool isTesla(J st) => '${(st['car'] as Map?)?['make'] ?? ''}'.toLowerCase() == 'tesla';

const _failed = {'unreachable': "We couldn't reach your car", 'not_allowed': "The car's data wasn't shared", 'wrong_account': "This account doesn't have this car"};

// the inspection's VIN for the link: the typed one, else the one read from the photo (only a full 17 characters)
String _vin(J st) {
  for (final v in ['${(st['car'] as Map?)?['vin'] ?? ''}', '${m(st, 'vals')['vin_read'] ?? ''}']) {
    if (v.length == 17) return v;
  }
  return '';
}

Widget _value(J? t) => switch (t?['status']) {
      'connected' => okVal('Added'),
      'reading' => plainVal('Reading'),
      'failed' => alertVal(amber, 'Not added'),
      _ => plainVal('Not connected'),
    };

class TeslaReportSection extends ConsumerWidget {
  final String id;
  const TeslaReportSection(this.id, {super.key});
  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final st = ref.watch(storeProvider).ins[id]!, t = st['tesla'] as J?;
    return Section(children: [
      RowList([
        RowBtn('Vehicle Condition Report', _value(t),
            sub: t?['status'] == 'failed' ? _failed[t?['failure_code']] ?? _failed['unreachable'] : null,
            onTap: () => showModalBottomSheet(context: context, isScrollControlled: true, backgroundColor: Colors.white, builder: (_) => _LinkSheet(id))),
      ]),
    ]);
  }
}

class _LinkSheet extends ConsumerStatefulWidget {
  final String id;
  const _LinkSheet(this.id);
  @override
  ConsumerState<_LinkSheet> createState() => _LinkSheetState();
}

class _LinkSheetState extends ConsumerState<_LinkSheet> {
  Timer? _poll;
  String? _error;

  @override
  void initState() {
    super.initState();
    _get();
    _poll = Timer.periodic(const Duration(seconds: 4), (_) => _get());
  }

  @override
  void dispose() {
    _poll?.cancel();
    super.dispose();
  }

  // the link (made once per inspection on the server) and its status
  bool _busy = false; // one call at a time: a slow first call is not followed by a second one that makes another link
  Future<void> _get() async {
    final st = store.ins[widget.id];
    if (st == null || _busy) return;
    _busy = true;
    try {
      final r = (st['tesla'] as Map?)?['url'] == null ? await store.api.teslaLink(widget.id, carLine(st), _vin(st)) : await store.api.teslaStatus(widget.id);
      store.mut(widget.id, (s) => s['tesla'] = r);
      if (mounted && _error != null) setState(() => _error = null);
    } catch (e) {
      if (mounted) setState(() => _error = apiError(e));
    } finally {
      _busy = false;
    }
  }

  @override
  Widget build(BuildContext context) {
    final t = ref.watch(storeProvider).ins[widget.id]?['tesla'] as J?, url = t?['url'] as String?;
    return SafeArea(
      child: Padding(
        padding: const EdgeInsets.fromLTRB(20, 20, 20, 16),
        child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Row(children: [
            const Expanded(child: Text('Vehicle Condition Report', style: TextStyle(fontSize: 17, fontWeight: FontWeight.w700))),
            _value(t),
          ]),
          const SizedBox(height: 16),
          if (url != null)
            Center(child: QrImageView(data: url, size: 240, backgroundColor: Colors.white))
          else
            SizedBox(height: 240, child: Center(child: _error == null ? const CircularProgressIndicator() : Text(_error!, style: const TextStyle(color: red)))),
          const SizedBox(height: 16),
          OutlinedButton.icon(
            onPressed: url == null ? null : () => SharePlus.instance.share(ShareParams(uri: Uri.parse(url))),
            icon: const Icon(LucideIcons.share, size: 18),
            label: const Text('Share link'),
          ),
        ]),
      ),
    );
  }
}
