# -*- coding: utf-8 -*-

from imio.helpers.content import get_vocab
from imio.helpers.content import uuidsToObjects
from plone.restapi.interfaces import ISerializeToJson
from plone.restapi.interfaces import ISerializeToJsonSummary
from plonemeeting.restapi.deserializer.dxcontent import _dx_to_at
from plonemeeting.restapi.serializer.base import BaseDXSerializeFolderToJson
from plonemeeting.core.content.meetingconfig import _at_to_dx
from plonemeeting.restapi.serializer.summary import PMBrainJSONSummarySerializer
from plonemeeting.core.interfaces import IMeetingConfig
from zope.component import adapter
from zope.interface import implementer
from zope.interface import Interface


class BaseSerializeConfigToJson(object):
    """ """

    def _get_readable_fields(self, obj, field_names=[]):
        """metadata_fields are given using the external (AT camelCase) names."""
        field_names = [_at_to_dx(name) for name in field_names or []]
        return super(BaseSerializeConfigToJson, self)._get_readable_fields(
            obj, field_names=field_names)

    def _include_fields(self, obj):
        """Serialized fields keep the external (AT camelCase) names."""
        result = super(BaseSerializeConfigToJson, self)._include_fields(obj)
        return {_dx_to_at(field_name): value
                for field_name, value in result.items()}

    def _include_choices_for(self, obj):
        """The ..__choices keys keep the external (AT camelCase) names."""
        result = super(BaseSerializeConfigToJson, self)._include_choices_for(obj)
        suffix = "__choices"
        return {(_dx_to_at(key[:-len(suffix)]) + suffix)
                if key.endswith(suffix) else key: value
                for key, value in result.items()}

    def _available_extra_includes(self, result):
        """ """
        result["@extra_includes"] = [
            "categories",
            "classifiers",
            "pod_templates",
            "searches",
            "proposing_groups",
            "associated_groups",
            "groups_in_charge"]
        return result

    def _extra_include(self, result):
        """ """
        extra_include = self._get_asked_extra_include()
        if "categories" in extra_include:
            categories = self.context.getCategories(onlySelectable=False)
            result["extra_include_categories"] = []
            for category in categories:
                serializer = self._get_serializer(category, "categories")
                result["extra_include_categories"].append(serializer())
            result["extra_include_categories_items_total"] = len(categories)

        if "classifiers" in extra_include:
            classifiers = self.context.getCategories(catType='classifiers', onlySelectable=False)
            result["extra_include_classifiers"] = []
            for classifier in classifiers:
                serializer = self._get_serializer(classifier, "classifiers")
                result["extra_include_classifiers"].append(serializer())
            result["extra_include_classifiers_items_total"] = len(classifiers)

        if "pod_templates" in extra_include:
            pod_templates = [obj for obj in self.context.podtemplates.objectValues()
                             if getattr(obj, 'enabled', False)]
            result["extra_include_pod_templates"] = []
            for pod_template in pod_templates:
                serializer = self._get_serializer(pod_template, "pod_templates")
                result["extra_include_pod_templates"].append(serializer())
            result["extra_include_pod_templates_items_total"] = len(pod_templates)

        if "searches" in extra_include:
            collections = [obj for obj in self.context.searches.searches_items.objectValues()
                           if (obj.portal_type == 'DashboardCollection' and obj.enabled)]
            result["extra_include_searches"] = []
            for collection in collections:
                serializer = self._get_serializer(collection, "searches")
                result["extra_include_searches"].append(serializer())
            result["extra_include_searches_items_total"] = len(collections)

        if "proposing_groups" in extra_include:
            orgs = self.context.getUsingGroups(theObjects=True)
            result["extra_include_proposing_groups"] = []
            for org in orgs:
                serializer = self._get_serializer(org, "proposing_groups")
                result["extra_include_proposing_groups"].append(serializer())
            result["extra_include_proposing_groups_items_total"] = len(orgs)

        if "associated_groups" in extra_include:
            vocab = get_vocab(
                self.context,
                'plonemeeting.core.vocabularies.associatedgroupsvocabulary')
            org_uids = [term.value for term in vocab._terms]
            orgs = uuidsToObjects(org_uids, ordered=True)
            result["extra_include_associated_groups"] = []
            for org in orgs:
                serializer = self._get_serializer(org, "associated_groups")
                result["extra_include_associated_groups"].append(serializer())
            result["extra_include_associated_groups_items_total"] = len(orgs)

        if "groups_in_charge" in extra_include:
            vocab = get_vocab(
                self.context,
                'plonemeeting.core.vocabularies.groupsinchargevocabulary')
            org_uids = [term.value for term in vocab._terms]
            orgs = uuidsToObjects(org_uids, ordered=True)
            result["extra_include_groups_in_charge"] = []
            for org in orgs:
                serializer = self._get_serializer(org, "groups_in_charge")
                result["extra_include_groups_in_charge"].append(serializer())
            result["extra_include_groups_in_charge_items_total"] = len(orgs)

        return result


@implementer(ISerializeToJson)
@adapter(IMeetingConfig, Interface)
class SerializeToJson(BaseSerializeConfigToJson, BaseDXSerializeFolderToJson):
    """ """


@implementer(ISerializeToJsonSummary)
@adapter(IMeetingConfig, Interface)
class SerializeToJsonSummary(BaseSerializeConfigToJson, PMBrainJSONSummarySerializer):
    """ """
