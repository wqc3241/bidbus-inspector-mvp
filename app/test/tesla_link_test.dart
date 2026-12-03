import 'package:bidbus_field/widgets/tesla_link.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('the Vehicle Condition Report row is for a Tesla only', () {
    expect(isTesla({'car': {'make': 'Tesla'}}), true);
    expect(isTesla({'car': {'make': 'TESLA'}}), true);
    expect(isTesla({'car': {'make': 'BMW'}}), false);
    expect(isTesla({}), false);
  });
}
