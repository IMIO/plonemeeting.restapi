# -*- coding: utf-8 -*-

from plone import api
from plone.autoform.interfaces import WRITE_PERMISSIONS_KEY
from plone.dexterity.utils import iterSchemata
from plone.restapi.deserializer import json_body
from plone.restapi.deserializer.dxcontent import DeserializeFromJson as DXDeserializeFromJson
from plone.restapi.interfaces import IDeserializeFromJson
from plone.supermodel.utils import mergedTaggedValueDict
from plonemeeting.core.content.meetingconfig import _AT_CAMEL_TO_DX_SNAKE
from plonemeeting.core.content.meetingconfig import _at_to_dx
from plonemeeting.core.interfaces import IMeetingItem
from zope.component import adapter
from zope.interface import implementer
from zope.interface import Interface
from imio.helpers.content import get_vocab
from zope.i18n import translate
from zope.schema import getFields
from zope.schema import List
from zope.schema.interfaces import ConstraintNotSatisfied
from zope.schema.interfaces import RequiredMissing


_DX_SNAKE_TO_AT_CAMEL = {v: k for k, v in _AT_CAMEL_TO_DX_SNAKE.items()}


def _dx_to_at(snake_name):
    """Map a DX snake_case field name back to the external (AT camelCase)
       name used by the plonemeeting.restapi JSON contract."""
    if snake_name in _DX_SNAKE_TO_AT_CAMEL:
        return _DX_SNAKE_TO_AT_CAMEL[snake_name]
    if "_" not in snake_name:
        return snake_name
    parts = snake_name.split("_")
    return parts[0] + "".join(part.capitalize() for part in parts[1:])


@implementer(IDeserializeFromJson)
@adapter(IMeetingItem, Interface)
class DeserializeFromJson(DXDeserializeFromJson):
    """JSON deserializer for DX MeetingItem.

    Replaces the former Archetypes deserializer (atcontent.py):
    - keeps the external JSON contract: payloads and validation errors use
      the AT camelCase field names (proposingGroup, copyGroups, ...);
    - keeps the AT-era validation semantics: MeetingItem.validate_<fieldName>
      methods are called and DX schema "required" is only enforced for
      fields required by the REST service (request var "_rest_required_fields")
      or explicitly given in the payload;
    - normalizes multi-valued field values stored as tuples by
      plonemeeting.core AT-compat code back to lists so zope.schema.List
      validation passes;
    - handles the "ignore_validation_for" parameter;
    - runs the bookkeeping of a save (local roles, groups in charge,
      committees, data changes history) when a service updates an item.
    """

    def _schema_field_names(self):
        names = set()
        for schema in iterSchemata(self.context):
            names.update(getFields(schema).keys())
        return names

    def _map_external_names(self, data):
        """Translate external camelCase keys to DX snake_case field names."""
        field_names = self._schema_field_names()
        mapped = {}
        for key, value in data.items():
            dx_key = _at_to_dx(key)
            if dx_key != key and dx_key in field_names and key not in field_names:
                mapped[dx_key] = value
            else:
                mapped[key] = value
        return mapped

    def _normalize_stored_tuples(self):
        """plonemeeting.core initializes multi-valued fields with tuples
           (AT storage compat), zope.schema.List validation expects lists."""
        context = self.context
        for schema in iterSchemata(context):
            for name, field in getFields(schema).items():
                if isinstance(field, List):
                    value = getattr(context, name, None)
                    if isinstance(value, tuple):
                        setattr(context, name, list(value))

    def _need_update_local_roles(self, data):
        """Do we need to update_local_roles before setting data on element?
           The local roles of the proposing group give the write permission
           of a field like "decision" or "internal_notes"."""
        write_permissions = {}
        for schema in iterSchemata(self.context):
            write_permissions.update(
                mergedTaggedValueDict(schema, WRITE_PERMISSIONS_KEY))
        return any(write_permissions.get(_at_to_dx(name)) for name in data)

    def __call__(self, validate_all=False, data=None, create=False,
                 mask_validation_errors=True):
        # the update service gives no data, the request body is the data.
        # A caller that gives the data, a bulk import for example, does
        # its own bookkeeping
        is_update = data is None and not create
        if data is None:
            data = json_body(self.request)
        data = self._map_external_names(data)

        if create:
            wfTool = api.portal.get_tool("portal_workflow")
            wf = wfTool.getWorkflowsFor(self.context)[0]
            wf.updateRoleMappingsFor(self.context)
            # some fields like "internal_notes" need local_roles to be set up
            # to be writable, so check if we need to update_local_roles
            # we do it only if required
            if "proposing_group" in data and self._need_update_local_roles(data):
                # for now self.context does not have any field set, we need
                # to set proposing_group so update_local_roles works
                self.context.proposing_group = data["proposing_group"]
                # the element was created detached (no Added event yet), make
                # sure it is initialized (local roles, adviceIndex, ...)
                from plonemeeting.core.events import item_added_or_initialized
                item_added_or_initialized(self.context)
                self.context.update_local_roles()

        self._normalize_stored_tuples()

        # "manually_linked_items" must be set through its AT-compat mutator
        # that keeps the links in sync on every linked items, a plain
        # attribute set (z3c.form datamanager) would not
        manually_linked = data.pop("manually_linked_items", None)

        if is_update:
            # same bookkeeping as the edit form, around the save
            self.context._before_form_save()

        result = super(DeserializeFromJson, self).__call__(
            validate_all=validate_all, data=data, create=create,
            mask_validation_errors=mask_validation_errors)

        if manually_linked is not None:
            from plone.uuid.interfaces import IUUID
            if IUUID(self.context, None) is not None:
                self.context.setManuallyLinkedItems(manually_linked)
            else:
                # during creation the UUID is not assigned yet, the links
                # synchronization is deferred to after the add (see the
                # _dx_aware_add service helper)
                self.request.set("_pm_pending_manually_linked", manually_linked)

        if is_update:
            self.context._after_form_save()

        return result

    def get_schema_data(self, data, validate_all, create=False):
        schema_data, errors = super(DeserializeFromJson, self).get_schema_data(
            data, validate_all, create)

        # only enforce DX schema "required" for fields given in the payload
        # or required by the REST service itself (AT era requiredness was
        # handled by the AT validate_<fieldName> validators)
        rest_required = self.request.get("_rest_required_fields", None)
        if validate_all and rest_required is not None:
            errors = [
                error for error in errors
                if not (isinstance(error.get("error"), RequiredMissing) and
                        error.get("field") not in data and
                        error.get("field") not in rest_required)]

        # AT-compat detailed vocabulary error message, DX only gives
        # a generic "Constraint not satisfied"
        if errors:
            fields = {}
            for schema in iterSchemata(self.context):
                fields.update(getFields(schema))
            for error in errors:
                exc = error.get("error")
                name = error.get("field")
                if not isinstance(exc, ConstraintNotSatisfied) or \
                   name not in fields or name not in data:
                    continue
                field = fields[name]
                value_type = getattr(field, "value_type", None) or field
                vocab_name = getattr(value_type, "vocabularyName", None)
                if vocab_name is None:
                    continue
                values = data[name]
                if not isinstance(values, list):
                    values = [values]
                # AT validated after values were set, and PM vocabularies
                # include stored values (there for restapi calls, see
                # ItemGroupsInChargeVocabulary), do the same: store the
                # value then recompute the vocabulary
                old_value = getattr(self.context, name, None)
                setattr(self.context, name, data[name])
                vocab = get_vocab(self.context, vocab_name)
                offending = [v for v in values if v not in vocab]
                if not offending:
                    # value is acceptable once stored, drop the error
                    error["field"] = None
                    continue
                # restore previous value and keep a detailed error
                setattr(self.context, name, old_value)
                label = translate(field.title, context=self.request)
                error["message"] = (
                    "Values %r are not allowed for vocabulary "
                    "of element %s." % (offending, label))
            errors = [error for error in errors
                      if not (isinstance(error.get("error"), ConstraintNotSatisfied) and
                              error.get("field") is None)]

        # AT-compat validate_<fieldName> validators, a custom validator
        # error replaces the DX schema errors for the same field. A bulk
        # deserialization can skip them: the data of a site that already
        # accepted it is the reference, not the validators.
        custom_errors = []
        schemas = () if self.request.get("skip_at_compat_validators") \
            else iterSchemata(self.context)
        for schema in schemas:
            for name in getFields(schema).keys():
                at_name = _dx_to_at(name)
                validator = getattr(self.context, "validate_%s" % at_name, None)
                if validator is None and at_name != name:
                    validator = getattr(self.context, "validate_%s" % name, None)
                if validator is None:
                    continue
                if name not in data and not validate_all:
                    # same rule as the schema fields: a field that the
                    # payload does not carry is only checked when every
                    # field is checked
                    continue
                if name in data:
                    value = data[name]
                else:
                    value = getattr(self.context, name, None)
                    if value is None:
                        # AT stored '' (not None) for unsubmitted text
                        # fields, some validators rely on that
                        value = u''
                msg = validator(value)
                if msg:
                    errors = [error for error in errors
                              if error.get("field") != name]
                    custom_errors.append(
                        {"field": name, "message": msg, "error": "ValidationError"})
        errors.extend(custom_errors)

        # enforce REST level required fields (AT era schema requiredness),
        # DX schema "required" may not produce an error for them
        # (e.g. "title" is not required on the DX schema)
        if validate_all and rest_required is not None:
            fields_in_error = [error.get("field") for error in errors]
            # some REST required fields like "title" are not schema fields
            for name in sorted(set([_at_to_dx(name) for name in rest_required])):
                if name in fields_in_error:
                    continue
                if name in data:
                    value = data[name]
                else:
                    value = getattr(self.context, name, None)
                if not value:
                    errors.append({"field": name,
                                   "message": "Required input is missing.",
                                   "error": "ValidationError"})

        # store the "externalIdentifier" if given, this is not a schema field
        # but an attribute set on the created element (SOAP WS heritage kept
        # in the REST contract), it is indexed in the portal_catalog
        if "externalIdentifier" in data:
            self.context.externalIdentifier = data["externalIdentifier"]

        # handle "ignore_validation_for" that will specifically
        # let ignore validation errors for given fields
        ignore_validation_for = json_body(self.request).get(
            "ignore_validation_for", [])
        if ignore_validation_for:
            ignored_names = set(ignore_validation_for)
            ignored_names.update(
                [_at_to_dx(field_name) for field_name in ignore_validation_for])
            errors = [error for error in errors
                      if error.get("field") not in ignored_names]

        # errors expose the external (AT camelCase) field names first,
        # like in the AT era: {'field': ..., 'message': ..., 'error': ...}
        reordered_errors = []
        for error in errors:
            field_name = error.get("field")
            if field_name:
                reordered = {"field": _dx_to_at(field_name),
                             "message": error.get("message")}
                reordered.update({k: v for k, v in error.items()
                                  if k not in ("field", "message")})
                error = reordered
            reordered_errors.append(error)

        return schema_data, reordered_errors
