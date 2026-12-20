import os
from uuid import uuid4
from rest_framework.exceptions import Throttled
from rest_framework.views import exception_handler


def hashed_name(instance, filename, folder):
    _, extension = os.path.splitext(filename)
    new_filename = f"{uuid4()}{extension.lower()}"
    return os.path.join(folder, new_filename)


def api_exception_handler(exc, context):
    response = exception_handler(exc, context)

    if isinstance(exc, Throttled):
        response.data = {
            "detail": "Muitas tentativas. Tente novamente mais tarde.",
            "detail_type": "error",
        }

    return response
