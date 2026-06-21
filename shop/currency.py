CURRENCY_RUB = 'RUB'
CURRENCY_BYN = 'BYN'
CURRENCY_USD = 'USD'

CURRENCY_CHOICES = [
    (CURRENCY_RUB, 'Российский рубль (₽)'),
    (CURRENCY_BYN, 'Белорусский рубль (Br)'),
    (CURRENCY_USD, 'Доллар США ($)'),
]

CURRENCY_SYMBOLS = {
    CURRENCY_RUB: '₽',
    CURRENCY_BYN: 'Br',
    CURRENCY_USD: '$',
}


def format_product_price(price, currency):
    if price is None:
        return None
    value = f'{price:.2f}'.rstrip('0').rstrip('.')
    if currency == CURRENCY_USD:
        return f'${value}'
    symbol = CURRENCY_SYMBOLS.get(currency, '')
    return f'{value} {symbol}'
