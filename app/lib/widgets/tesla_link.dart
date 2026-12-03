// Tesla only: the seller's Vehicle Condition Report. The inspector taps the row and the phone's Messages app opens with
// the seller's link written to the seller's number; the seller signs in to Tesla whenever they like and Bidbus reads
// the car once. Nothing in the inspection waits for it: the reports show the reading once it is there (server app/tesla.py).
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:url_launcher/url_launcher.dart';

import '../data/ql.dart';
import '../logic/insp.dart';
import '../screens/home.dart' show carLine;
import '../services/api.dart';
import '../services/store.dart';
import '../services/team.dart';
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

// the seller's phone from the appointment, when the inspection has one
String _phone(J st) {
  final k = (st['appt'] as Map?)?['key'];
  if (k == null) return '';
  for (final a in team.appts) {
    if (a['key'] == k) {
      final d = '${a['seller_phone'] ?? ''}'.replaceAll(RegExp(r'[^\d+]'), '');
      return d.length == 10 ? '+1$d' : d;
    }
  }
  return '';
}

// Messages with the link written in: iOS takes the body after '&', Android after '?'
Uri smsUri(String phone, String url) {
  final body = Uri.encodeComponent('Add your Vehicle Condition Report to your Bidbus listing: $url');
  return Uri.parse('sms:$phone${Platform.isIOS ? '&' : '?'}body=$body');
}

Widget _value(J? t) => switch (t?['status']) {
      'connected' => okVal('Added'),
      'reading' => plainVal('Reading'),
      'failed' => alertVal(amber, 'Not added'),
      _ => plainVal(t?['url'] == null ? 'Send link' : 'Link sent'),
    };

class TeslaReportSection extends ConsumerStatefulWidget {
  final String id;
  const TeslaReportSection(this.id, {super.key});
  @override
  ConsumerState<TeslaReportSection> createState() => _TeslaReportSectionState();
}

class _TeslaReportSectionState extends ConsumerState<TeslaReportSection> {
  bool _busy = false; // one call at a time: a slow first call is not followed by a second one that makes another link

  @override
  void initState() {
    super.initState();
    if ((store.ins[widget.id]?['tesla'] as Map?)?['url'] != null) _status();
  }

  // the latest status, for the row
  Future<void> _status() async {
    try {
      final r = await store.api.teslaStatus(widget.id);
      store.mut(widget.id, (s) => s['tesla'] = r);
    } catch (_) {}
  }

  // the link (made once per inspection on the server), then Messages to the seller
  Future<void> _send() async {
    final st = store.ins[widget.id];
    if (st == null || _busy) return;
    _busy = true;
    try {
      final r = await store.api.teslaLink(widget.id, carLine(st), _vin(st));
      store.mut(widget.id, (s) => s['tesla'] = r);
      await launchUrl(smsUri(_phone(st), '${r['url']}'));
    } catch (e) {
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(apiError(e))));
    } finally {
      _busy = false;
    }
  }

  @override
  Widget build(BuildContext context) {
    final t = ref.watch(storeProvider).ins[widget.id]!['tesla'] as J?;
    return Section(children: [
      RowList([
        RowBtn('Vehicle Condition Report', _value(t),
            sub: t?['status'] == 'failed' ? _failed[t?['failure_code']] ?? _failed['unreachable'] : null, onTap: _send),
      ]),
    ]);
  }
}
