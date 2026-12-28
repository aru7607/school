from rest_framework.views import exception_handler


def schoolos_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is not None:
        if isinstance(response.data, dict) and "detail" in response.data:
            message = response.data["detail"]
        elif isinstance(response.data, dict):
            message = "Validation error"
        else:
            message = str(response.data)
        response.data = {
            "error": True,
            "status_code": response.status_code,
            "message": message,
            "details": response.data,
        }
    return response
