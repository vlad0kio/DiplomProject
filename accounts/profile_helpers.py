from decimal import Decimal, InvalidOperation

from django.conf import settings

from .validators import validate_avatar


def yandex_maps_api_key():
    return getattr(settings, 'YANDEX_MAPS_API_KEY', '') or ''


def apply_avatar_update(profile, post_data, files):
    errors = []
    if post_data.get('remove_avatar') == '1':
        if profile.avatar:
            profile.avatar.delete(save=False)
        profile.avatar = None
        return errors

    uploaded = files.get('avatar')
    if not uploaded:
        return errors

    ok, message = validate_avatar(uploaded)
    if not ok:
        errors.append(message)
        return errors

    if profile.avatar:
        profile.avatar.delete(save=False)
    profile.avatar = uploaded
    return errors


def apply_shop_update(profile, post_data):
    errors = []

    if post_data.get('clear_shop') == '1':
        profile.shop_name = ''
        profile.shop_address = ''
        profile.shop_latitude = None
        profile.shop_longitude = None
        return errors

    profile.shop_name = post_data.get('shop_name', '').strip()[:120]
    profile.shop_address = post_data.get('shop_address', '').strip()[:255]

    lat_raw = post_data.get('shop_latitude', '').strip()
    lng_raw = post_data.get('shop_longitude', '').strip()

    if not lat_raw and not lng_raw:
        if profile.shop_name or profile.shop_address:
            if not profile.has_shop_location:
                errors.append('Укажите точку магазина на карте')
        return errors

    if not lat_raw or not lng_raw:
        errors.append('Укажите точку магазина на карте')
        return errors

    try:
        lat = Decimal(lat_raw)
        lng = Decimal(lng_raw)
    except (InvalidOperation, ValueError):
        errors.append('Некорректные координаты на карте')
        return errors

    if lat < -90 or lat > 90 or lng < -180 or lng > 180:
        errors.append('Координаты выходят за допустимые пределы')
        return errors

    profile.shop_latitude = lat
    profile.shop_longitude = lng
    return errors
