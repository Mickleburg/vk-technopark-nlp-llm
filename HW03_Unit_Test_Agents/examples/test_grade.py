from grade import grade


def test_grade_1():
    assert grade(60) == 'pass'


def test_grade_2():
    assert grade(55) == 'fail'
