"""Повторное заполнение полей формы после ошибки валидации."""


def bind_post(request, *field_names):
    if request.method != 'POST':
        return {}
    return {name: request.POST.get(name, '') for name in field_names}


def bind_post_checked(request, field_name):
    if request.method != 'POST':
        return False
    return field_name in request.POST
