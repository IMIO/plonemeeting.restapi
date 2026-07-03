# -*- coding: utf-8 -*-

from imio.restapi.serializer.base import DefaultJSONSummarySerializer
from OFS.interfaces import IItem
from plone.restapi.interfaces import ISerializeToJsonSummary
from plonemeeting.restapi.serializer.base import ContentSerializeToJson
from Products.ZCatalog.interfaces import ICatalogBrain
from zope.component import adapter
from zope.interface import implementer
from zope.interface import Interface


@implementer(ISerializeToJsonSummary)
@adapter(ICatalogBrain, Interface)
class PMBrainJSONSummarySerializer(DefaultJSONSummarySerializer, ContentSerializeToJson):
    """ISerializeToJsonSummary adapter for brain."""

    @property
    def _additional_fields(self):
        """By default add 'UID' to returned data."""
        return ["id", "UID", "enabled", "created", "modified"]

    def _get_metadata_fields_name(self):
        """May be overrided when necessary."""
        name = "metadata_fields"
        extra_include_name = getattr(self, "_extra_include_name", None)
        if extra_include_name is not None:
            name = "extra_include_{0}_metadata_fields".format(extra_include_name)
        return name

    def _init(self):
        """ """
        self.metadata_fields = []
        self.asked_extra_include = []
        self.asked_additional_values = []
        self.asked_includes = []
        self.fullobjects = False

    def __call__(self):
        """ """
        try:
            result = super(PMBrainJSONSummarySerializer, self).__call__()
        except KeyError:
            # the brain object does not exist anymore (lost brain),
            # Zope 5 raises KeyError when waking such a brain up,
            # serialize what we can from the brain metadata only
            result = self._serialize_lost_brain()

        # call _init so elements like self.fullobjects are initialized
        self._init()

        result = self._after__call__(self.context, result)
        return result

    def _serialize_lost_brain(self):
        """Serialize a brain which object was deleted without unindex,
           only using catalog metadata."""
        from plone.restapi.serializer.converters import json_compatible
        brain = self.context
        result = {}
        for field in self.metadata_fields():
            if field.startswith("_") or field in self.blocklisted_attributes:
                continue
            accessor = self.field_accessors.get(field, field)
            value = getattr(brain, accessor, None)
            try:
                if callable(value):
                    value = value()
            except Exception:
                value = None
            if field == "@type" and value is None:
                value = brain.portal_type
            result[field] = json_compatible(value)
        return result


@implementer(ISerializeToJsonSummary)
@adapter(IItem, Interface)
class PMJSONSummarySerializer(PMBrainJSONSummarySerializer):
    """ISerializeToJsonSummary adapter for object (not brain)."""
