# -*- coding: utf-8 -*-

from imio.history.interfaces import IImioHistory
from plonemeeting.core.tests.PloneMeetingTestCase import DEFAULT_USER_PASSWORD
from plonemeeting.restapi.testing import PM_REST_TEST_ADD_PROFILE_FUNCTIONAL
from plonemeeting.restapi.tests.base import BaseTestCase
from zope.component import getAdapter

import transaction


class testServiceUpdate(BaseTestCase):
    """PATCH method."""

    layer = PM_REST_TEST_ADD_PROFILE_FUNCTIONAL

    def tearDown(self):
        self.api_session.close()
        transaction.abort()

    def test_restapi_update_item_runs_bookkeeping(self):
        """A PATCH on an item updates the local roles of the item and adds
           the changed historized fields to the data changes history."""
        cfg = self.meetingConfig
        cfg.historized_item_attributes = ('description', )
        cfg.record_item_history_states = (self._stateMappingFor('itemcreated'), )
        self._addPrincipalToGroup('pmCreator1', self.vendors_creators)
        self.changeUser('pmCreator1')
        item = self.create('MeetingItem', description='<p>Old description</p>')
        self.assertIn(self.developers_creators, item.__ac_local_roles__)
        transaction.commit()
        self.api_session.auth = ("pmCreator1", DEFAULT_USER_PASSWORD)
        response = self.api_session.patch(
            item.absolute_url(),
            json={"proposingGroup": self.vendors_uid,
                  "description": "<p>New description</p>"})
        self.assertEqual(response.status_code, 204, response.content)
        transaction.begin()
        self.assertEqual(item.getProposingGroup(), self.vendors_uid)
        self.assertIn(self.vendors_creators, item.__ac_local_roles__)
        self.assertNotIn(self.developers_creators, item.__ac_local_roles__)
        datachanges = getAdapter(item, IImioHistory, 'data_changes').getHistory()
        self.assertEqual(len(datachanges), 1)
        self.assertIn('description', datachanges[0]['changes'])


def test_suite():
    from plonemeeting.core.tests.PloneMeetingTestCase import makeSuite
    from unittest import TestSuite

    suite = TestSuite()
    # add a prefix to avoid every PM tests to be executed
    suite.addTest(makeSuite(testServiceUpdate, prefix="test_restapi_"))
    return suite
