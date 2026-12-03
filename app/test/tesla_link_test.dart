import 'package:bidbus_field/widgets/tesla_link.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('the Vehicle Condition Report row is for a Tesla only', () {
    expect(isTesla({'car': {'make': 'Tesla'}}), true);
    expect(isTesla({'car': {'make': 'TESLA'}}), true);
    expect(isTesla({'car': {'make': 'BMW'}}), false);
    expect(isTesla({}), false);
  });

  test('Messages opens to the seller with the link written in', () {
    final u = smsUri('+17145550142', 'https://seller.example/i/abc').toString();
    expect(u, startsWith('sms:+17145550142'));
    expect(u, contains('body=Add%20your%20Vehicle%20Condition%20Report%20to%20your%20Bidbus%20listing%3A%20https%3A%2F%2Fseller.example%2Fi%2Fabc'));
  });
}
