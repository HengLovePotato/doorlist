"""Make DRF's serializer and field classes subscriptable at runtime.

The type stubs describe them as generics (``Serializer[Any]``), but the real
classes aren't. This must be imported before any module that subclasses them,
which is why ``AccountsConfig.ready()`` imports it before URLs are loaded.
"""

from rest_framework import fields, serializers


def _class_getitem(cls: type, *_args: object) -> type:
    return cls


for _cls in (serializers.BaseSerializer, fields.Field):
    if not hasattr(_cls, "__class_getitem__"):
        setattr(_cls, "__class_getitem__", classmethod(_class_getitem))  # noqa: B010
