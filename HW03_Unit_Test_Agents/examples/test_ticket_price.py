from ticket_price import ticket_price


def test_ticket_price_1():
    assert ticket_price(5) == 0


def test_ticket_price_2():
    assert ticket_price(12) == 5


def test_ticket_price_3():
    assert ticket_price(25) == 10


def test_ticket_price_4():
    assert ticket_price(18) == 10
