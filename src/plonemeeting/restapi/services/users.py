# -*- coding: utf-8 -*-

from plone.restapi.services.users.get import UsersGet
from plonemeeting.restapi.utils import get_poweraccess_configs
from zope.interface import implementer
from zope.publisher.interfaces import IPublishTraverse


@implementer(IPublishTraverse)
class PMUsersGet(UsersGet):
    def __init__(self, context, request):
        # call UsersGet.__init__ so portal_membership/acl_users are set up,
        # then use request.form as query instead of parsed QUERY_STRING
        super(PMUsersGet, self).__init__(context, request)
        self.query = self.request.form.copy()
        self.search_term = self.query.get("search", "")

    def has_permission_to_query(self):
        return get_poweraccess_configs()

    def has_permission_to_enumerate(self):
        return get_poweraccess_configs()

    def has_permission_to_access_user_info(self):
        return get_poweraccess_configs()
