import calendar
from collections import Counter
from datetime import date, timedelta

CATEGORIES = ('Earned Leave', 'Casual Leave', 'Hospitality Leave')
LEVELS = ('Employee', 'Manager', 'VP', 'HR', 'Labor category')
BANDS = ('B1', 'B2', 'B3', 'B4', 'B5')
EARNED_GRANT_DAYS = (1, 16)
CASUAL_DAYS = 2
HOSPITALITY_DAYS = 15
# These are fictional company closure dates, not an official public-holiday schedule.
HOLIDAYS = dict([
    ('01-01', 'New Year closure'), ('01-14', 'Company holiday'), ('01-26', 'Company holiday'),
    ('02-16', 'Winter break'), ('03-10', 'Company holiday'), ('03-25', 'Company holiday'),
    ('04-03', 'Spring break'), ('04-14', 'Company holiday'), ('05-01', 'Company holiday'),
    ('06-19', 'Midyear holiday'), ('07-03', 'Company holiday'), ('08-15', 'Company holiday'),
    ('09-07', 'Company holiday'), ('09-18', 'Company holiday'), ('10-02', 'Company holiday'),
    ('10-19', 'Company holiday'), ('11-09', 'Company holiday'), ('11-20', 'Company holiday'),
    ('12-24', 'Year-end closure'), ('12-25', 'Year-end closure'), ('12-31', 'Year-end closure'),
])


def working_days(start: date, end: date):
    for offset in range((end - start).days + 1):
        day = start + timedelta(days=offset)
        if day.weekday() < 5 and day.strftime('%m-%d') not in HOLIDAYS:
            yield day


def earned_days(joined: date, as_of: date) -> int:
    if joined > as_of:
        return 0
    cursor = joined.replace(day=1)
    total = 0
    while cursor <= as_of:
        total += sum(joined <= cursor.replace(day=grant) <= as_of for grant in EARNED_GRANT_DAYS)
        cursor += timedelta(days=calendar.monthrange(cursor.year, cursor.month)[1])
    return total


def period(category, day):
    if category == 'Casual Leave':
        return day.strftime('%Y-%m')
    if category == 'Hospitality Leave':
        return str(day.year)
    return 'all'


def usage(requests):
    used = Counter()
    for item in requests:
        for day in working_days(date.fromisoformat(item['start_date']), date.fromisoformat(item['end_date'])):
            used[item['category'], period(item['category'], day)] += 1
    return used


def limit(category, joined, today):
    if category == 'Earned Leave':
        return earned_days(joined, today)
    return CASUAL_DAYS if category == 'Casual Leave' else HOSPITALITY_DAYS


def month_holidays(first, last):
    return [{'date': date(first.year, first.month, int(key[-2:])).isoformat(), 'name': name}
            for key, name in HOLIDAYS.items()
            if int(key[:2]) == first.month and int(key[-2:]) <= last.day]
