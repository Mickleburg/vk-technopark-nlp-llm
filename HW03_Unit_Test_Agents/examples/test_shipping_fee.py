from shipping_fee import shipping_fee


def test_shipping_fee_1():
    assert shipping_fee(100) == 0


def test_shipping_fee_2():
    assert shipping_fee(99) == 10
